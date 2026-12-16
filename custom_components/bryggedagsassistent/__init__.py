"""Prefer the original Lovelace workflow. Keep an open P1 brew reachable."""
from contextlib import closing
from pathlib import Path
import sqlite3

from .contracts import DOMAIN, VERSION


def has_open_p1(path):
    if not path.exists():
        return False
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        return db.execute("SELECT 1 FROM open_sessions LIMIT 1").fetchone() is not None


async def async_setup_entry(hass, entry):
    path = Path(hass.config.path(".storage", DOMAIN, "brewday.sqlite"))
    if await hass.async_add_executor_job(has_open_p1, path):
        from . import p1_adapter
        return await p1_adapter.async_setup_entry(hass, entry)
    from . import dashboard
    return await dashboard.setup(hass, entry, path.parent / "lovelace")


async def async_unload_entry(hass, entry):
    if hass.data[DOMAIN].get("worker"):
        from . import p1_adapter
        return await p1_adapter.async_unload_entry(hass, entry)
    from . import dashboard
    return await dashboard.unload(hass, entry)
