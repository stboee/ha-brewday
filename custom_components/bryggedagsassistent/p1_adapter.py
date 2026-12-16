"""P1. Loading the domain does not open a database or import HA in the test runner."""
from pathlib import Path

from .contracts import DOMAIN, SIDEBAR_ICON, VERSION, sidebar_title
from .worker import Worker


async def async_setup_entry(hass, entry):
    from homeassistant.components import panel_custom
    from homeassistant.components.http import StaticPathConfig
    from .transport import register

    state = hass.data.setdefault(DOMAIN, {})
    if state.get("worker"):
        return False
    worker = Worker()
    try:
        path = Path(hass.config.path(".storage", DOMAIN, "brewday.sqlite"))
        await worker.open(path, create=entry.data.get("initialize", False), timezone=hass.config.time_zone)
        if entry.data.get("initialize"):
            hass.config_entries.async_update_entry(entry, data={"initialize": False})
        url = f"/{DOMAIN}/panel.js"
        if not state.get("registered"):
            await hass.http.async_register_static_paths(
                [StaticPathConfig(url, str(Path(__file__).with_name("panel.js")), False)])
            register(hass, state, worker.service.contracts.spec)
            state["registered"] = True
        await panel_custom.async_register_panel(
            hass, frontend_url_path=DOMAIN, webcomponent_name="brewday-panel",
            sidebar_title=sidebar_title(hass.config.language), sidebar_icon=SIDEBAR_ICON, require_admin=True,
            module_url=f"{url}?v={VERSION}")
        state["worker"] = worker
        return True
    except BaseException:
        await worker.shutdown()
        raise


async def async_unload_entry(hass, entry):
    from homeassistant.components import frontend
    state = hass.data[DOMAIN]
    worker = state.pop("worker")
    for binding in tuple(state.get("bindings", ())):
        binding.release()
    frontend.async_remove_panel(hass, DOMAIN)
    await worker.shutdown()
    return True
