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


async def exercise(hass, session, icons):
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
    flow = hass.config_entries.flow
    form = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert form["type"] == "form", form["type"]
    created = await flow.async_configure(form["flow_id"], {})
    assert created["type"] == "create_entry", created["type"]
    entry = created["result"]
    assert entry.state is ConfigEntryState.LOADED, entry.state
    assert entry.title == "Brew Day Assistant"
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
    from homeassistant.components.lovelace.const import LOVELACE_DATA
    from homeassistant.helpers.template import Template
    import re
    assert entry.state is ConfigEntryState.LOADED, entry.state
    await hass.async_add_executor_job(check_migration)
    print("OK: existing Lovelace template and backup preserved in .storage/brewday")
    panel = hass.data[frontend.DATA_PANELS][DOMAIN]
    assert panel.sidebar_icon == "mdi:hops" and panel.sidebar_title == "Brew Day"
    print("OK: loaded native Lovelace panel")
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


async def main(folder, icons):
    hass = core.HomeAssistant(str(folder))
    loader.async_setup(hass)
    config = {"homeassistant": {"time_zone": "Europe/Oslo", "country": "NO"},
              "http": {"server_host": ["127.0.0.1"], "server_port": 18123},
              "frontend": {}, "brands": {}}
    try:
        async with asyncio.timeout(340):
            assert await bootstrap.async_from_config_dict(config, hass) is hass
            await hass.async_start()
            async with aiohttp.ClientSession() as session:
                await exercise(hass, session, icons)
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
        asyncio.run(main(root, icons))
