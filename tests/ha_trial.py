"""Disposable Docker smoke test. Only loopback, only temporary synthetic users."""
import asyncio
from hashlib import sha256
from importlib.metadata import version
import json
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from unittest.mock import patch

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


async def exercise(hass, version_id, session, ipl, panel_bytes, icons):
    flow = hass.config_entries.flow
    form = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert form["type"] == "form", form["type"]
    # Bootstrap the previous installation in isolation. All subsequent reloads
    # use the real read-only open-session check, including the changeover.
    with patch("custom_components." + DOMAIN + ".has_open_p1", return_value=True):
        created = await flow.async_configure(form["flow_id"], {})
    assert created["type"] == "create_entry", created["type"]
    entry = created["result"]
    assert entry.state is ConfigEntryState.LOADED, entry.state
    assert entry.title == "Brew Day Assistant"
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
    for endpoint in ("integration", "marketplace"):
        for file in ("icon.png", "icon@2x.png"):
            url = f"{BASE}/api/brands/{endpoint}/{DOMAIN}/{file}?placeholder=no"
            async with session.get(url, headers={"Authorization": "Bearer " + owner}) as resp:
                assert resp.status == 200 and await resp.read() == icons[file], (url, resp.status)
    print("OK: Brew Day Assistant, HA and Marketplace both serve the packaged icons")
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
    hass.config_entries.async_update_entry(entry, title="Bryggedagsassistent")
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert entry.title == "Brew Day Assistant"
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
    await original(hass, entry, owner, other, session)
    print("OK: version gate, subscribe, IPL, start, Innmesk, note, reload, one restoration, end, unload")


async def original(hass, entry, owner, other, session):
    from homeassistant.components.lovelace.const import LOVELACE_DATA
    from homeassistant.helpers.template import Template
    import re
    old = Path(hass.config.path(".storage", DOMAIN, "lovelace"))
    new = Path(hass.config.path(".storage", "brewday", "lovelace"))
    sample = "referansetemplate-2026-09-26-IPL-schema-1.0.json"

    def seed_legacy_library():
        # A closed v2026.12.16.1 library in this run's temporary HA config.
        (old / "templates").mkdir(parents=True)
        (old / "templates" / sample).write_bytes((HERE / "ipl-1.0.json").read_bytes())
        (old / "template-backups").mkdir()
        (old / "template-backups" / "prior.json").write_bytes(b"original backup")

    def check_migration():
        assert not old.exists()
        assert (new / "templates" / sample).read_bytes() == (HERE / "ipl-1.0.json").read_bytes()
        assert (new / "template-backups" / "prior.json").read_bytes() == b"original backup"

    await hass.async_add_executor_job(seed_legacy_library)
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED, entry.state
    await hass.async_add_executor_job(check_migration)
    print("OK: existing Lovelace template and backup preserved in .storage/brewday")
    panel = hass.data[frontend.DATA_PANELS][DOMAIN]
    assert panel.sidebar_icon == "mdi:hops" and panel.sidebar_title == "Brew Day"
    print("OK: migrated default name and switched from closed P1 to Lovelace")
    dashboard = hass.data[LOVELACE_DATA].dashboards[DOMAIN]
    config = await dashboard.async_load(True)
    assert [view["title"] for view in config["views"]] == ["Bryggedag", "Templateeditor", "Teknisk"]
    assert hass.data[frontend.DATA_PANELS][DOMAIN].require_admin
    raw = json.dumps(config, ensure_ascii=False)
    ids = set(re.findall(r"\w+\." + DOMAIN + r"_\w+", raw))
    missing = [uid for uid in ids if hass.states.get(uid) is None]
    assert len(ids) == 34 and not missing and ".brygging_" not in raw, (len(ids), missing)
    assert len(hass.data[DOMAIN]["controller"].entities) == 230
    print("OK: 3 tabs, 34 dashboard references, 230 compatible entities")

    async def editor(socket, mid, op, payload, fail=None):
        from importlib import import_module
        current = import_module("custom_components." + DOMAIN + ".contracts").VERSION
        await socket.send_json(dict(id=mid, type=DOMAIN + "/editor", op=op, payload=payload, version=current))
        async with asyncio.timeout(12):
            while True:
                reply = await socket.receive_json()
                if reply.get("id") == mid and reply["type"] == "result":
                    break
        if fail:
            assert not reply["success"] and reply["error"]["code"] == fail, reply
            return
        assert reply["success"], reply
        return reply["result"]

    def state(key):
        return hass.states.get("sensor." + DOMAIN + "_" + key)

    async def call(ws, mid, kind, key, value=None, denied=False):
        service = {"button": "press", "select": "select_option", "text": "set_value", "number": "set_value"}[kind]
        data = {} if value is None else {"option" if kind == "select" else "value": value}
        await ws.send_json(dict(id=mid, type="call_service", domain=kind, service=service,
                                target={"entity_id": kind + "." + DOMAIN + "_" + key}, service_data=data))
        async with asyncio.timeout(15):
            while True:
                reply = await ws.receive_json()
                if reply.get("id") == mid and reply.get("type") == "result":
                    assert reply["success"] != denied, reply
                    return

    guest = await connect(session, other)
    await call(guest, 1, "select", "template", sample, denied=True)
    await editor(guest, 2, "list", {}, "unauthorized")
    assert state("aktiv_template").state == "Ingen valgt"
    await guest.close()
    ws = await connect(session, owner)
    # /screen exists only in this throwaway loopback test. Confirm its working
    # HTTP endpoint before taking screenshots (HA otherwise covers the cards).
    if Path("/screen").is_dir():
        async with await connect(session, owner) as admin:
            await admin.send_json(dict(id=1, type="http/config"))
            response = await admin.receive_json()
            assert response["success"]
            if response["result"]["pending"] is not None:
                await admin.send_json(dict(id=2, type="http/config/promote"))
                assert (await admin.receive_json())["success"]
    await call(ws, 1, "select", "template", sample)
    assert state("aktiv_template").state == sample, state("kommandoresultat")
    # Only the disposable Docker test has a host-side browser rendezvous.
    if Path("/screen").is_dir():
        from homeassistant.components.lovelace.dashboard import LovelaceYAML
        from homeassistant.components.lovelace.const import LOVELACE_DATA
        original_path = "brygging-original"
        reference = LovelaceYAML(hass, original_path, dict(title="Bryggedag", mode="yaml", show_in_sidebar=False,
            require_admin=True, filename=f"custom_components/{DOMAIN}/dashboard.yaml"))
        hass.data[LOVELACE_DATA].dashboards[original_path] = reference
        frontend.async_register_built_in_panel(hass, "lovelace", frontend_url_path=original_path,
            sidebar_title="Bryggedag", show_in_sidebar=False, require_admin=True, config={"mode":"yaml"})

        async def compare(stage):
            # Give both dashboards identical readings, including the seconds in the countdown.
            for uid in ids:
                item = hass.states.get(uid)
                hass.states.async_set(uid.replace("." + DOMAIN + "_", ".brygging_"), item.state, dict(item.attributes))
            signal = Path("/screen") / stage
            await hass.async_add_executor_job(signal.write_text, owner)
            async with asyncio.timeout(115):
                while not await hass.async_add_executor_job(signal.with_suffix(".done").exists):
                    await asyncio.sleep(.25)

        await compare("edit")
    async with await connect(session, owner) as author:
        opened = await editor(author, 1, "open", {"file": sample})
        testfile = "editor-integration-test.json"
        request = dict(file=testfile, plan=opened["plan"])
        created = await editor(author, 2, "create", request)
        assert created["plan"]["phases"][1]["duration_min"] == 20
        request["rev"] = created["rev"]
        request["plan"]["note"] = "Ny kopi"
        written = await editor(author, 3, "save", request)
        await editor(author, 4, "save", request, "invalid")
        await editor(author, 5, "delete", dict(file=testfile, rev=written["rev"]))
        await editor(author, 6, "draft", {"dirty": True})
        await call(author, 7, "button", "start", denied=True)
        assert state("status").state == "idle"
        await editor(author, 8, "draft", {"dirty": False})
    await call(ws, 2, "number", "fase_01_varighet_min", 42)
    assert state("aktiv_template").attributes["dirty"]
    await call(ws, 3, "button", "forkast_templateendringer")
    await call(ws, 4, "button", "start")
    assert state("aktiv_fase").attributes["planned_duration_min"] == 150, state("kommandoresultat")
    async with await connect(session, owner) as author:
        await editor(author, 1, "create", request, "invalid")
    await call(ws, 5, "button", "neste_fase")
    assert state("aktiv_fase").state == "Innmesk", state("kommandoresultat")
    await call(ws, 6, "text", "fasepunktkommentar", "Måling 76,5")
    if Path("/screen").is_dir():
        # Hold displayed readings still during the pixel comparison only.
        hass.data[DOMAIN]["controller"].cancel()
        hass.data[DOMAIN]["controller"].cancel = lambda: None
        await compare("active")
    await call(ws, 7, "button", "lagre_fasepunktkommentar")
    await call(ws, 8, "button", "pause")
    assert state("status").state == "paused"
    for n in (0, 1):
        if n:
            hass.config_entries.async_update_entry(entry, title="Prøvebryggeri")
            assert await hass.config_entries.async_reload(entry.entry_id)
            assert entry.title == "Prøvebryggeri"
        assert state("siste_fasepunktkommentar").attributes["comment_text"] == "Måling 76,5"
        assert state("neste_fasepunkt").attributes["phasepoint_name"] == "Fyll meskevann"
    print("OK: HA service calls, edits, discard, Innmesk, note and paused recovery")
    await call(ws, 9, "button", "fortsett")
    await call(ws, 10, "button", "bekreft_fasepunkt")
    points = state("fasepunktoversikt").attributes["phasepoints"]
    assert points[0]["name"] == "Fyll meskevann" and not points[0]["requires_confirmation"]
    assert points[0]["status"] != "Bekreftet"
    assert points[1]["name"] == "Temperatur innmesk." and points[1]["status"] == "Bekreftet", points[:2]
    for group in config["views"][0]["cards"]:
        if group.get("title") == "Tidslinje":
            rendered = Template(group["cards"][1]["content"], hass).async_render()
            assert "Innmesk" in rendered and "15 min" in rendered, rendered
    await call(ws, 11, "button", "tilbake")
    assert state("aktiv_fase").state == "Oppvarming av bryggevann"
    await call(ws, 12, "button", "avslutt")
    await call(ws, 13, "button", "klargjor_ny_bryggedag")
    assert state("status").state == "idle", state("kommandoresultat")
    await call(ws, 14, "button", "generer_historisk_rapport")
    for kind in ("ordinary", "historical"):
        url = state("rapportarkiv").attributes[kind + "_latest_url"]
        assert url, state("kommandoresultat")
        async with session.get(BASE + url.split("?")[0]) as resp:
            assert resp.status == 401, resp.status
        async with session.get(BASE + url) as resp:
            assert resp.status == 200, resp.status
            assert "Måling 76,5" in await resp.text()
    await ws.close()
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert DOMAIN not in hass.data[LOVELACE_DATA].dashboards
    assert DOMAIN not in hass.data[frontend.DATA_PANELS]
    print("OK: native HA markdown, back, ordinary and historical report, signed links, unload")


async def main(folder, meta, panel_bytes, ipl, icons):
    hass = core.HomeAssistant(str(folder))
    loader.async_setup(hass)
    config = {"homeassistant": {"time_zone": "Europe/Oslo", "country": "NO"},
              "http": {"server_host": ["127.0.0.1"], "server_port": 18123},
              "frontend": {}, "brands": {}}
    # Let HA load panel_custom through the integration manifest. An explicit
    # empty mapping is an invalid YAML panel (missing name), not an empty list.
    try:
        async with asyncio.timeout(340):
            assert await bootstrap.async_from_config_dict(config, hass) is hass
            await hass.async_start()
            async with aiohttp.ClientSession() as session:
                await exercise(hass, meta["version"], session, ipl, panel_bytes, icons)
    finally:
        await hass.async_stop(force=True)


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    assert __debug__, "Run with assertions enabled"
    build = json.loads((HERE / "build.json").read_bytes())
    assert version("homeassistant") == build["target"]["core"]
    asset = HERE / (DOMAIN + ".zip")
    assert sha256(asset.read_bytes()).hexdigest() == build["archives"][asset.name]
    with ZipFile(asset) as archive:
        assert json.loads(archive.read("manifest.json"))["name"] == "Brew Day Assistant"
        icons = {name: archive.read("brand/" + name) for name in ("icon.png", "icon@2x.png")}
    with TemporaryDirectory() as work:
        root = Path(work)
        # A fresh config normally redirects all frontend requests to the setup wizard.
        # Model an initialized synthetic home before HA opens this temporary directory.
        from homeassistant.components.onboarding import STORAGE_KEY, STORAGE_VERSION, STEPS
        (root / ".storage").mkdir(exist_ok=True)
        (root / ".storage" / STORAGE_KEY).write_text(json.dumps(dict(
            key=STORAGE_KEY, version=STORAGE_VERSION, minor_version=1, data=dict(done=STEPS))))
        component = root / "custom_components" / DOMAIN
        with ZipFile(asset) as archive:
            archive.extractall(component)
        _check_loadable_manifest(component, DOMAIN)
        print("OK: Marketplace manifest", build["version"], "on HA", version("homeassistant"))
        asyncio.run(main(root, build, (component / "panel.js").read_bytes(), (HERE / "ipl-1.0.json").read_bytes(), icons))
