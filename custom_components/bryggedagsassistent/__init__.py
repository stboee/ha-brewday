"""Prefer the original Lovelace workflow. Keep an open P1 brew reachable."""
from contextlib import closing
from pathlib import Path
import sqlite3

from .contracts import DOMAIN, NAME, VERSION


def has_open_p1(path):
    if not path.exists():
        return False
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        return db.execute("SELECT 1 FROM open_sessions LIMIT 1").fetchone() is not None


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
    path = Path(hass.config.path(".storage", DOMAIN, "brewday.sqlite"))
    if await hass.async_add_executor_job(has_open_p1, path):
        from . import p1_adapter
        loaded = await p1_adapter.async_setup_entry(hass, entry)
    else:
        from . import dashboard
        root = await hass.async_add_executor_job(library_root, path.parent.parent)
        loaded = await dashboard.setup(hass, entry, root)
    if loaded and entry.title == "Bryggedagsassistent":
        hass.config_entries.async_update_entry(entry, title=NAME)
    return loaded


async def async_unload_entry(hass, entry):
    if hass.data[DOMAIN].get("worker"):
        from . import p1_adapter
        return await p1_adapter.async_unload_entry(hass, entry)
    from . import dashboard
    return await dashboard.unload(hass, entry)
