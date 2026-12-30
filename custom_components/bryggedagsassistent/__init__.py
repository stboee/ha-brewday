"""Brew Day Assistant. Load the native Lovelace dashboard and JSON archive."""
from pathlib import Path

from .contracts import DOMAIN, NAME, VERSION


def library_root(storage):
    """Move only closed Lovelace data within the same HA storage volume."""
    old = storage / DOMAIN / "lovelace"
    new = storage / "brewday" / "lovelace"
    if any(p.is_symlink() for p in (old.parent, new.parent, old, new)):
        raise ValueError("Kontroller lagringsstiene. Symbolske lenker kan ikke flyttes automatisk.")
    if old.exists():
        if new.exists():
            raise ValueError("Begge bryggearkiver finnes. Avklar riktig kopi før oppstart.")
        current = old / "current.json"
        if current.exists() or current.is_symlink():
            return old
        new.parent.mkdir(mode=0o700, exist_ok=True)
        old.rename(new)
    return new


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
