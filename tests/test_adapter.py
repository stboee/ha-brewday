"""Run setup, subscriptions, API and unload with explicit, minimal HA test doubles."""
import asyncio
from contextlib import contextmanager
import json
import importlib
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from test_runtime import CLIENT, IPL, VERSION

from bryggedagsassistent.p1_adapter import DOMAIN, async_setup_entry, async_unload_entry


@contextmanager
def fake_ha():
    modules = {k: ModuleType(k) for k in ("homeassistant", "homeassistant.components",
               "homeassistant.components.http", "probatio")}
    modules["probatio"].Required = lambda name: name
    http = modules["homeassistant.components.http"]
    http.StaticPathConfig = lambda *args: args
    http.HomeAssistantView = object
    components = modules["homeassistant.components"]
    components.panel_custom = SimpleNamespace(async_register_panel=AsyncMock())
    components.frontend = SimpleNamespace(async_remove_panel=Mock())
    commands = {}
    def decorate(shape):
        def capture(fn):
            fn.path = shape["type"]
            return fn
        return capture
    components.websocket_api = SimpleNamespace(
        async_register_command=lambda hass, fn: commands.update({fn.path: fn}),
        websocket_command=decorate, require_admin=lambda fn: fn, async_response=lambda fn: fn,
        event_message=lambda mid, payload: (mid, payload))
    with patch.dict(sys.modules, modules):
        sys.modules.pop("bryggedagsassistent.transport", None)
        yield components, commands


class Connection:
    def __init__(self):
        self.user = SimpleNamespace(id="A", is_admin=True)
        self.subscriptions = {}
        self.send_message, self.send_result, self.send_error = Mock(), Mock(), Mock()


class Request(dict):
    content_type = "application/json"

    def __init__(self, raw):
        super().__init__(hass_user=SimpleNamespace(is_admin=True))
        self.headers = {"Authorization": "Bearer test", "X-Panel-Version": VERSION}
        self.content = self
        self.raw = raw

    async def iter_chunked(self, size):
        for i in range(0, len(self.raw), size):
            yield self.raw[i:i+size]


class Adapter(unittest.IsolatedAsyncioTestCase):
    async def test_editor_connections(self):
        with fake_ha() as (components, commands):
            sys.modules["homeassistant.core"] = SimpleNamespace(callback=lambda fn: fn)
            sys.modules["bryggedagsassistent.dashboard"] = SimpleNamespace(now=lambda: 1)
            components.frontend.add_extra_js_url = Mock()
            components.frontend.remove_extra_js_url = Mock()
            api = importlib.import_module("bryggedagsassistent.editor_api")
            controller = Mock(closed=False, drafts=set(), lock=asyncio.Lock())
            state = {"controller": controller}
            hass = SimpleNamespace(data={DOMAIN: state}, http=SimpleNamespace(async_register_static_paths=AsyncMock()))
            await api.register(hass, state)
            api.unregister(hass)
            await api.register(hass, state)
            hass.http.async_register_static_paths.assert_awaited_once()
            handle = commands[DOMAIN + "/editor"]
            first, second = Connection(), Connection()

            async def mark(connection, mid, dirty, version=VERSION):
                await handle(hass, connection, dict(id=mid, version=version, op="draft", payload={"dirty": dirty}))

            await mark(first, 1, True, "old")
            first.send_error.assert_called_once()
            self.assertFalse(controller.drafts)
            await mark(first, 2, True)
            await mark(first, 3, True)
            await mark(second, 1, True)
            self.assertEqual(len(controller.drafts), 2)
            await mark(first, 4, False)
            self.assertEqual(len(controller.drafts), 1)
            self.assertFalse(first.subscriptions)
            # HA runs each remaining subscription callback on disconnect.
            for close in second.subscriptions.values():
                close()
            self.assertFalse(controller.drafts)
            self.assertEqual(controller.publish.call_count, 4)

    async def test_config_flow(self):
        class Flow:
            def __init_subclass__(cls, *, domain):
                cls.domain = domain

            async def async_set_unique_id(self, uid):
                self.unique = uid

            def _abort_if_unique_id_configured(self):
                if self.configured:
                    raise RuntimeError("already_configured")

            def async_show_form(self, *, step_id):
                return step_id

            def async_create_entry(self, *, title, data):
                return title, data

        with fake_ha():
            sys.modules["homeassistant"].config_entries = SimpleNamespace(ConfigFlow=Flow)
            flow = importlib.import_module(DOMAIN + ".config_flow").BrewdayFlow()
            flow.configured = False
            self.assertEqual(await flow.async_step_user(), "user")
            self.assertEqual(flow.domain, DOMAIN)
            self.assertEqual(flow.unique, DOMAIN)
            self.assertEqual(await flow.async_step_user({}), ("Brew Day Assistant", {"initialize": True}))
            flow.configured = True
            with self.assertRaisesRegex(RuntimeError, "already_configured"):
                await flow.async_step_user({})

    async def test_lifecycle(self):
        with TemporaryDirectory() as tmp, fake_ha() as (components, routes):
            config = SimpleNamespace(path=lambda *args: str(Path(tmp, *args)), time_zone="Europe/Oslo", language="nb")
            http = SimpleNamespace(async_register_static_paths=AsyncMock(), register_view=Mock())
            entries = SimpleNamespace(async_update_entry=lambda e, data: setattr(e, "data", data))
            hass = SimpleNamespace(data={}, config=config, http=http, config_entries=entries,
                                   async_create_task=asyncio.create_task)
            entry = SimpleNamespace(data={"initialize": True})
            self.assertTrue(await async_setup_entry(hass, entry))
            self.assertFalse(await async_setup_entry(hass, entry))
            self.assertEqual(len(routes), 13)
            self.assertFalse(entry.data["initialize"])
            components.panel_custom.async_register_panel.assert_awaited_once()
            options = components.panel_custom.async_register_panel.await_args.kwargs
            self.assertEqual(options["sidebar_title"], "Bryggedag")
            self.assertEqual(options["sidebar_icon"], "mdi:hops")
            self.assertTrue(components.panel_custom.async_register_panel.await_args.kwargs["require_admin"])
            self.assertEqual(len(http.async_register_static_paths.await_args.args[0]), 1)
            view = http.register_view.call_args.args[0]
            self.assertTrue(view.requires_auth)
            conn = Connection()
            async def request(op, number=1, data=None):
                msg = {"id": number, "type": DOMAIN + "/v1/" + op}
                if data is not None:
                    msg["payload"] = data
                await routes[msg["type"]](hass, conn, msg)
                return conn.send_result.call_args.args[-1]

            try:
                self.assertTrue((await request("hello", 1, CLIENT))["compatible"])
                await request("subscribe", 2)
                self.assertEqual(conn.send_message.call_args.args[0][1]["stream_seq"], 1)
                res = await view.post(Request(IPL))
                self.assertEqual(res.status, 200)
                data = json.loads(res.body)["candidate"]
                outcome = await request("publish", 3, dict(operation="import", request_id="a",
                                        template_id=None, base_revision=None, name="IPL", candidate=data))
                self.assertEqual(outcome["revision"], 1)
                self.assertEqual(conn.send_message.call_args.args[0][1]["stream_seq"], 2)
                forbidden = Request(IPL)
                forbidden["hass_user"].is_admin = False
                self.assertEqual((await view.post(forbidden)).status, 403)
                outdated = Request(IPL)
                outdated.headers["X-Panel-Version"] = "old"
                self.assertEqual((await view.post(outdated)).status, 409)
                self.assertEqual((await view.post(Request(b"x"*5242881))).status, 413)
                stop = conn.subscriptions.pop(2)
                stop()
                await asyncio.sleep(0)
                await asyncio.sleep(0)
                self.assertFalse(hass.data[DOMAIN]["worker"].clients)
            finally:
                self.assertTrue(await async_unload_entry(hass, entry))
            self.assertFalse(conn.subscriptions)
            self.assertFalse(hass.data[DOMAIN]["bindings"])
            self.assertEqual((await view.post(Request(IPL))).status, 503)
            await request("plans", 4)
            conn.send_error.assert_called_once()
            self.assertTrue(await async_setup_entry(hass, entry))
            try:
                http.async_register_static_paths.assert_awaited_once()
                http.register_view.assert_called_once()
                self.assertTrue((await request("hello", 5, CLIENT))["compatible"])
                await request("subscribe", 6)
                self.assertEqual((await request("plans", 7))[0]["name"], "IPL")
                # Match HA's unsubscribe-all order: run each handler before deleting it.
                worker = hass.data[DOMAIN]["worker"]
                await request("draft", 8, dict(template_id=outcome["resource_id"], base_revision=1, dirty=True))
                self.assertTrue(worker.service.drafts)
                for key, callback in list(conn.subscriptions.items()):
                    callback()
                    del conn.subscriptions[key]
                self.assertFalse(worker.clients)
                self.assertFalse(hass.data[DOMAIN]["bindings"])
                self.assertTrue((await request("hello", 9, CLIENT))["compatible"])
                await request("subscribe", 10)
                self.assertFalse(worker.service.drafts)
                self.assertEqual(len(worker.clients), 1)
                self.assertEqual(len(worker.service.clients), 1)
                await request("subscribe", 11)
                self.assertEqual(conn.send_error.call_args.args[1], "conflict")
                # Withdrawal during command execution must prevent commit.
                def cancel_before_commit(*args):
                    conn.subscriptions.pop(10)()
                gate = asyncio.Event()
                unblock = asyncio.Event()
                work = worker.work
                async def delayed(fn, *args):
                    if fn == worker.service.call:
                        gate.set()
                        await unblock.wait()
                    return await work(fn, *args)
                with patch.object(worker, "work", delayed):
                    task = asyncio.create_task(request("start", 12, dict(template_id=outcome["resource_id"],
                          template_revision=1, request_id="disconnected", draft_choice="clean")))
                    await asyncio.wait_for(gate.wait(), 3)
                    cancel_before_commit()
                    unblock.set()
                    await task
                self.assertIsNone(worker.service.current)
                self.assertFalse(worker.clients)
                await request("hello", 13, CLIENT)
                await request("subscribe", 14)
                await request("hello", 15, CLIENT)
                self.assertNotIn(14, conn.subscriptions)
                await request("subscribe", 16)
                self.assertEqual(len(hass.data[DOMAIN]["bindings"]), 1)
            finally:
                await async_unload_entry(hass, entry)
            self.assertFalse(conn.subscriptions)
            self.assertFalse(hass.data[DOMAIN]["bindings"])
            self.assertEqual(components.frontend.async_remove_panel.call_count, 2)
