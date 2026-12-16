"""Disposable Docker smoke test. Only loopback, only temporary synthetic users."""
import asyncio
from hashlib import sha256
from importlib.metadata import version
import json
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import aiohttp
from homeassistant import bootstrap, core, loader
from homeassistant.auth.const import GROUP_ID_ADMIN, GROUP_ID_USER
from homeassistant.components import frontend
from homeassistant.components.marketplace.repositories.integration import _check_loadable_manifest
from homeassistant.config_entries import ConfigEntryState, SOURCE_USER

HERE = Path(__file__).resolve().parent
DOMAIN = "bryggedagsassistent"
PREFIX = DOMAIN + "/v1/"
BASE = "http://127.0.0.1:18123"


async def token(hass, group):
    user = await hass.auth.async_create_user("Synthetic " + group, group_ids=[group], local_only=True)
    refresh = await hass.auth.async_create_refresh_token(user, client_id=BASE + "/")
    return hass.auth.async_create_access_token(refresh, "127.0.0.1")


async def connect(session, access):
    ws = await session.ws_connect(BASE + "/api/websocket")
    assert (await ws.receive_json())["type"] == "auth_required"
    await ws.send_json(dict(type="auth", access_token=access))
    assert (await ws.receive_json())["type"] == "auth_ok"
    return ws


async def request(ws, mid, name, data=None, *, rejected=False):
    msg = dict(id=mid, type=PREFIX + name)
    if data is not None:
        msg["payload"] = data
    await ws.send_json(msg)
    async with asyncio.timeout(15):
        while True:
            response = await ws.receive_json()
            if response["id"] == mid and response["type"] == "result":
                break
    if rejected:
        assert not response["success"] and response["error"]["code"] == "unauthorized", response
        return
    assert response["success"], response
    if name == "subscribe":
        event = await asyncio.wait_for(ws.receive_json(), 10)
        assert event["id"] == mid and event["type"] == "event"
        return event["event"]
    return response.get("result")


async def exercise(hass, version_id, session, ipl, panel_bytes):
    flow = hass.config_entries.flow
    form = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert form["type"] == "form", form["type"]
    created = await flow.async_configure(form["flow_id"], {})
    assert created["type"] == "create_entry", created["type"]
    entry = created["result"]
    assert entry.state is ConfigEntryState.LOADED, entry.state
    assert "panel_custom" in hass.config.components
    assert hass.data[frontend.DATA_PANELS][DOMAIN].require_admin
    duplicate = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    # Core checks single_config_entry before invoking the integration's flow.
    assert duplicate["type"] == "abort", duplicate["type"]
    assert duplicate["reason"] == "single_instance_allowed", duplicate["reason"]
    assert hass.config_entries.async_entries(DOMAIN) == [entry]
    assert entry.state is ConfigEntryState.LOADED
    print("OK: config flow, administrator panel, duplicate blocked")
    owner = await token(hass, GROUP_ID_ADMIN)
    other = await token(hass, GROUP_ID_USER)
    hello = dict(api=1, panel_version=version_id)
    async with session.get(BASE + "/" + DOMAIN + "/panel.js?v=" + version_id) as response:
        assert response.status == 200 and await response.read() == panel_bytes
    for access, status in ((other, 403), (owner, 200)):
        headers = {"Authorization": "Bearer " + access, "Content-Type": "application/json",
                   "X-Panel-Version": version_id}
        async with session.post(BASE + "/api/" + PREFIX + "import", data=ipl, headers=headers) as response:
            assert response.status == status, response.status
            if status == 200:
                candidate = (await response.json())["candidate"]
    guest = await connect(session, other)
    await request(guest, 1, "hello", hello, rejected=True)
    await guest.close()
    print("OK: static module, HTTP import, ordinary user denied HTTP and WebSocket")
    ws = await connect(session, owner)
    assert not (await request(ws, 1, "hello", dict(hello, panel_version="old")))["compatible"]
    assert (await request(ws, 2, "hello", hello))["compatible"]
    assert (await request(ws, 3, "subscribe"))["active"] is None
    pub = await request(ws, 4, "publish", dict(operation="import", request_id="trial_import",
                        template_id=None, name="IPL", base_revision=None, candidate=candidate))
    assert pub["result"] == "applied"
    start = await request(ws, 5, "start", dict(template_id=pub["resource_id"], template_revision=1,
                          request_id="trial_start", draft_choice="clean"))
    assert start["receipt"]["result"] == "applied", start
    sid = start["receipt"]["resource_id"]
    advance = await request(ws, 6, "command", dict(action="next", request_id="trial_next",
                            session_id=sid, revision=start["receipt"]["revision"], phase_id=1,
                            attempt=1, point_id=None, note=None, photos=[], confirmed=True))
    assert advance["result"] == "applied", advance
    note = "Innmesk – prøvenotat"
    saved = await request(ws, 7, "command", dict(action="note", request_id="trial_note",
                          session_id=sid, revision=advance["revision"], phase_id=2,
                          attempt=1, point_id=1, note=note, photos=[], confirmed=False))
    assert saved["result"] == "applied", saved
    await ws.close()
    assert await hass.config_entries.async_reload(entry.entry_id)
    ws = await connect(session, owner)
    assert (await request(ws, 1, "hello", hello))["compatible"]
    restored = (await request(ws, 2, "subscribe"))["active"]
    assert restored["session_id"] == sid
    assert (restored["phase_id"], restored["attempt"]) == (2, 1)
    assert restored["last_note"]["payload"]["note"] == note
    history = await request(ws, 3, "history", dict(session_id=sid))
    recoveries = [row for row in history if row["kind"] == "state_restored"]
    assert len(recoveries) == 1
    assert recoveries[0]["point_id"] == 1
    assert sum(row["kind"] == "noted" for row in history) == 1
    ended = await request(ws, 4, "command", dict(action="end", request_id="trial_end",
                         session_id=sid, revision=restored["revision"], phase_id=restored["phase_id"],
                         attempt=1, point_id=None, note=None, photos=[], confirmed=True))
    assert ended["result"] == "applied", ended
    assert (await request(ws, 5, "close_status", dict(session_id=sid)))["report_state"] == "pending"
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert DOMAIN not in hass.data[frontend.DATA_PANELS]
    assert not hass.data[DOMAIN]["bindings"]
    await ws.close()
    print("OK: version gate, subscribe, IPL, start, Innmesk, note, reload, one restoration, end, unload")


async def main(folder, meta, panel_bytes, ipl):
    hass = core.HomeAssistant(str(folder))
    loader.async_setup(hass)
    config = {"homeassistant": {"time_zone": "Europe/Oslo", "country": "NO"},
              "http": {"server_host": ["127.0.0.1"], "server_port": 18123},
              "frontend": {}}
    # Let HA load panel_custom through the integration manifest. An explicit
    # empty mapping is an invalid YAML panel (missing name), not an empty list.
    try:
        async with asyncio.timeout(240):
            assert await bootstrap.async_from_config_dict(config, hass) is hass
            await hass.async_start()
            async with aiohttp.ClientSession() as session:
                await exercise(hass, meta["version"], session, ipl, panel_bytes)
    finally:
        await hass.async_stop(force=True)


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    assert __debug__, "Run with assertions enabled"
    build = json.loads((HERE / "build.json").read_bytes())
    assert version("homeassistant") == build["target"]["core"]
    asset = HERE / (DOMAIN + ".zip")
    assert sha256(asset.read_bytes()).hexdigest() == build["archives"][asset.name]
    with TemporaryDirectory() as work:
        root = Path(work)
        component = root / "custom_components" / DOMAIN
        with ZipFile(asset) as archive:
            archive.extractall(component)
        _check_loadable_manifest(component, DOMAIN)
        print("OK: Marketplace manifest", build["version"], "on HA", version("homeassistant"))
        asyncio.run(main(root, build, (component / "panel.js").read_bytes(), (HERE / "ipl-1.0.json").read_bytes()))
