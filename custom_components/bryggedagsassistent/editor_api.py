"""Admin-only operations on the same lock as brew commands and ticks."""
import probatio as schema
from homeassistant.components import frontend, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import callback

from .contracts import DOMAIN, ROOT, VERSION, Fault
from .workspace import Transfers

ROUTE = f"/brewday-assets/{VERSION}"
MODULE = ROUTE + "/editor-card.js"
COMMAND = f"{DOMAIN}/editor"


async def register(hass, state):
    if not state.get("editor_registered"):
        files = ("library.js", "library.css", "workspace.html", "workspace.js", "media.js", "editor-card.js", "template-editor.html", "template-editor.js")
        await hass.http.async_register_static_paths([
            StaticPathConfig(f"{ROUTE}/{name}", str(ROOT / name), False) for name in files
        ])
        websocket_api.async_register_command(hass, handle)
        state["editor_registered"] = True
    frontend.add_extra_js_url(hass, MODULE)


def unregister(hass):
    frontend.remove_extra_js_url(hass, MODULE)


def draft(controller, connection, dirty):
    """One marker per authenticated connection. Browser keeps the actual draft."""
    key = (DOMAIN, "editor", controller)
    slots = connection.subscriptions
    if dirty and key not in slots:
        marker = object()
        controller.drafts.add(marker)

        @callback
        def detach():
            controller.drafts.discard(marker)
            if not controller.closed:
                controller.publish()

        slots[key] = detach
        controller.publish()
    elif not dirty and key in slots:
        slots.pop(key)()


@websocket_api.websocket_command({schema.Required("type"): COMMAND,
                                  schema.Required("op"): str,
                                  schema.Required("version"): str,
                                  schema.Required("payload"): dict})
@websocket_api.require_admin
@websocket_api.async_response
async def handle(hass, connection, msg):
    from .dashboard import now

    controller = hass.data.get(DOMAIN, {}).get("controller")
    mid, op, data = msg["id"], msg["op"], msg["payload"]
    if msg["version"] != VERSION or not controller:
        connection.send_error(mid, "unavailable", "Oppdater siden for å laste riktig editorversjon.")
        return
    async with controller.lock:
        if controller.closed:
            connection.send_error(mid, "unavailable", "Integrasjonen er lukket.")
            return
        try:
            if op == "draft" and type(data.get("dirty")) is bool:
                draft(controller, connection, data["dirty"])
                result = {}
            else:
                slot = (DOMAIN, "transfers", controller)
                if slot not in connection.subscriptions:
                    channel = await hass.async_add_executor_job(Transfers)

                    @callback
                    def cleanup():
                        hass.async_add_executor_job(channel.tmp.cleanup)

                    cleanup.channel = channel
                    connection.subscriptions[slot] = cleanup
                transfers = connection.subscriptions[slot].channel

                def work():
                    stamp = now()
                    reply = transfers.run(controller.brew, stamp, op, data, bool(controller.drafts))
                    snapshot = controller.brew.project(stamp) if op in ("create", "save", "delete","resolve","rename","copy","restore","purge","observe","repair","act","scan","undoSwap") else None
                    return reply, snapshot

                result, snapshot = await hass.async_add_executor_job(work)
                if snapshot:
                    controller.snapshot = controller.signed(snapshot)
                    controller.publish()
            connection.send_result(mid, result)
        except (Fault, ValueError) as exc:
            connection.send_error(mid, "invalid", str(exc))
        except (KeyError, TypeError, IndexError, RecursionError):
            connection.send_error(mid, "invalid", "Kontroller feltene i templaten.")
        except OSError:
            connection.send_error(mid, "storage", "Kunne ikke lese eller skrive filen. Kontroller lagringen.")
