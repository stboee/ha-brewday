"""Native Lovelace operator views and the combined template editor."""
import asyncio
from datetime import timedelta
import re
from time import time_ns

from aiohttp import web
from homeassistant.components import frontend
from homeassistant.components.http import HomeAssistantView
from homeassistant.components.http.auth import async_sign_path
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.components.lovelace.dashboard import LovelaceYAML
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_time_interval

from .archive import REPORT, atomic
from .brew import Brew
from . import editor_api
from .contracts import DOMAIN, ROOT, SIDEBAR_ICON, sidebar_title

PLATFORMS = ("button", "number", "select", "sensor", "text")
ROUTE = f"/api/{DOMAIN}/rapport/"
BINDING = re.compile(r"\b(button|number|select|sensor|text)\.brygging_(\w+)")


def now():
    return time_ns() // 1000000


def bind(root, spec, mapping):
    raw = (ROOT / "dashboard.yaml").read_text(encoding="utf-8")
    expected = {(conf["platform"], key) for key, conf in spec.items()}
    if not set(BINDING.findall(raw)) <= expected or set(mapping) != expected:
        raise HomeAssistantError("Dashboardet mangler en eller flere aktive entiteter")
    data = BINDING.sub(lambda match: mapping[match.groups()], raw)
    atomic(root / "dashboard.yaml", data.encode("utf-8"))


class ReportView(HomeAssistantView):
    requires_auth = True
    name = f"api:{DOMAIN}:rapport"
    url = ROUTE + "{filename}"

    def __init__(self, hass):
        self.hass = hass

    async def get(self, request, filename):
        hass = self.hass
        controller = hass.data[DOMAIN].get("controller")
        if not controller or not REPORT.fullmatch(filename):
            raise web.HTTPNotFound
        path = controller.brew.archive.reports / filename
        def read():
            return path.read_bytes() if path.is_file() and not path.is_symlink() else None
        data = await hass.async_add_executor_job(read)
        if data is None:
            raise web.HTTPNotFound
        return web.Response(body=data, content_type="text/html", charset="utf-8",
                            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                                     "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'"})


class Controller:
    def __init__(self, hass, brew):
        self.hass, self.brew = hass, brew
        self.entities = {}
        self.lock = asyncio.Lock()
        self.closed = False
        self.links = {}
        self.drafts = set()
        self.snapshot = self.signed((brew.values, brew.attrs, brew.options))

    def signed(self, snapshot):
        values, attrs, options = snapshot
        reports = attrs["rapportarkiv"].copy()
        for kind in ("ordinary", "historical"):
            name = reports[kind + "_latest_filename"]
            if name:
                old, expiry, url = self.links.get(kind, (None, 0, None))
                if name != old or now() >= expiry:
                    url = async_sign_path(self.hass, ROUTE + name, timedelta(hours=2), use_content_user=True)
                    self.links[kind] = name, now() + 3600000, url
                reports[kind + "_latest_url"] = url
        return values, dict(attrs, rapportarkiv=reports), options

    def publish(self):
        values, attrs, options = self.snapshot
        active = attrs["aktiv_template"]
        state = dict(active, dirty=bool(active["dirty"] or self.drafts))
        snapshot = values, dict(attrs, aktiv_template=state), options
        for entity in self.entities.values():
            if entity.update_snapshot(snapshot):
                entity.async_write_ha_state()

    async def tick(self, _):
        if not self.lock.locked() and (self.brew.active or any(now() >= v[1] for v in self.links.values())):
            await self.apply()

    async def apply(self, key=None, value=None):
        async with self.lock:
            if self.closed:
                raise HomeAssistantError("Bryggedag er stengt")
            if key == "start" and self.drafts:
                raise HomeAssistantError("Lagre eller forkast ulagrede endringer i Templateeditor før start.")
            result = await self.hass.async_add_executor_job(self.brew.run, now(), key, value)
            self.snapshot = self.signed(result)
            self.publish()


async def setup(hass, entry, root):
    state = hass.data.setdefault(DOMAIN, {})
    dashboards = hass.data[LOVELACE_DATA].dashboards
    if DOMAIN in dashboards or frontend.async_panel_exists(hass, DOMAIN):
        raise HomeAssistantError("Adressen for bryggedashboardet er allerede i bruk")
    brew = await hass.async_add_executor_job(Brew, root, hass.config.time_zone, now())
    controller = state["controller"] = Controller(hass, brew)
    if not state.get("reports_registered"):
        hass.http.register_view(ReportView(hass))
        state["reports_registered"] = True
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        mapping = {(brew.spec[k]["platform"], k): e.entity_id for k, e in controller.entities.items()}
        await hass.async_add_executor_job(bind, root, brew.spec, mapping)
        config = dict(title=sidebar_title(hass.config.language), icon=SIDEBAR_ICON,
                      mode="yaml", show_in_sidebar=True,
                      require_admin=True, filename=f".storage/{root.parent.name}/lovelace/dashboard.yaml")
        panel = LovelaceYAML(hass, DOMAIN, config)
        await panel.async_load(True)
        await editor_api.register(hass, state)
        dashboards[DOMAIN] = panel
        frontend.async_register_built_in_panel(hass, "lovelace", frontend_url_path=DOMAIN,
            sidebar_title=config["title"], sidebar_icon=config["icon"], require_admin=True, config={"mode": "yaml"})
        controller.cancel = async_track_time_interval(hass, controller.tick, timedelta(seconds=1))
    except BaseException:
        dashboards.pop(DOMAIN, None)
        state.pop("controller", None)
        await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
        raise
    return True


async def unload(hass, entry):
    state = hass.data[DOMAIN]
    controller = state["controller"]
    async with controller.lock:
        controller.closed = True
        if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
            controller.closed = False
            return False
        controller.cancel()
        editor_api.unregister(hass)
        hass.data[LOVELACE_DATA].dashboards.pop(DOMAIN, None)
        frontend.async_remove_panel(hass, DOMAIN)
        state.pop("controller")
    return True
