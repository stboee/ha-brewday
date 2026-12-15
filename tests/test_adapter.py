"""Run setup, subscriptions, API and unload with explicit, minimal HA test doubles."""
import asyncio
from contextlib import contextmanager
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from test_runtime import CLIENT, IPL, VERSION

from bryggedagsassistent import DOMAIN, async_setup_entry, async_unload_entry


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
    async def test_lifecycle(self):
        with TemporaryDirectory() as tmp, fake_ha() as (components, routes):
            config = SimpleNamespace(path=lambda *args: str(Path(tmp, *args)), time_zone="Europe/Oslo")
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
            finally:
                await async_unload_entry(hass, entry)
            self.assertEqual(components.frontend.async_remove_panel.call_count, 2)
