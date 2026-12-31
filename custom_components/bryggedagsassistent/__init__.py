"""Brew Day Assistant. Load the native Lovelace dashboard and JSON archive."""
from pathlib import Path

from .contracts import DOMAIN, NAME, VERSION


def library_root(storage):
    """Keep all earlier archives intact, including legacy lovelace/current.json."""
    root = storage / "brewday"
    if root.is_symlink():
        raise ValueError("Kontroller lagringsstien for brewday.")
    return root


async def async_setup_entry(hass, entry):
    from . import dashboard
    storage = Path(hass.config.path(".storage"))
    root = await hass.async_add_executor_job(library_root, storage)
    loaded = await dashboard.setup(hass, entry, root)
    if loaded and entry.title == "Bryggedagsassistent":
        hass.config_entries.async_update_entry(entry, title=NAME)
    return loaded


async def async_unload_entry(hass, entry):
    from . import dashboard
    return await dashboard.unload(hass, entry)
