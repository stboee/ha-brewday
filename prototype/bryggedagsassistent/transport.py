"""Thin HA transport. No raw files on the public panel path."""
from aiohttp import web
try:
    import probatio as schema
except ImportError:
    import voluptuous as schema
from homeassistant.components import websocket_api
from homeassistant.components.http import HomeAssistantView

from .contracts import DOMAIN, VERSION, Fault
from .plans import parse_v1


def register(hass, state, spec):
    prefix = f"{DOMAIN}/v{spec['api']}/"
    for name, incoming, *_ in spec["routes"]:
        if name != "import":
            websocket_api.async_register_command(hass, route(prefix + name, name, incoming, state))

    class ImportView(HomeAssistantView):
        url = "/api/" + prefix + "import"
        name = "api:" + DOMAIN + ":import"
        requires_auth = True

        async def post(self, request):
            worker = state.get("worker")
            try:
                user = request["hass_user"]
                if not user.is_admin or not request.headers.get("Authorization", "").startswith("Bearer "):
                    raise Fault("forbidden", "Krever administrator.")
                if not worker or worker.closed:
                    raise Fault("unavailable", "Tjenesten er ikke aktiv.")
                if request.headers.get("X-Panel-Version") != VERSION:
                    raise Fault("version", "Oppdater panelet.")
                if request.content_type != "application/json" or request.headers.get("Content-Encoding"):
                    raise Fault("invalid", "Velg ukomprimert JSON.")
                raw = bytearray()
                async for chunk in request.content.iter_chunked(65536):
                    if len(raw) + len(chunk) > spec["max_json_bytes"]:
                        raise Fault("limit", "Velg fil på maks 5 MiB.")
                    raw.extend(chunk)
                if worker.closed or worker.pending >= 16:
                    raise Fault("unavailable", "Prøv igjen senere.")
                worker.pending += 1
                try:
                    result = await worker.work(parse_v1, worker.service.contracts, bytes(raw))
                finally:
                    worker.pending -= 1
                if not user.is_admin or worker.closed:
                    raise Fault("forbidden", "Ingen tilgang.")
                return web.json_response(result, headers={"Cache-Control": "no-store"})
            except Fault as exc:
                status = {"invalid": 400, "forbidden": 403, "limit": 413, "version": 409}
                return web.json_response(exc.error, status=status.get(exc.error["code"], 503))

    hass.http.register_view(ImportView())


def route(path, name, incoming, state):
    shape = {schema.Required("type"): path}
    if incoming != "-":
        shape[schema.Required("payload")] = dict

    @websocket_api.websocket_command(shape)
    @websocket_api.require_admin
    @websocket_api.async_response
    async def handle(hass, connection, msg):
        worker = state.get("worker")
        mid = msg["id"]
        if not worker:
            connection.send_error(mid, "unavailable", "Tjenesten er ikke aktiv.")
            return
        client = connection
        def allowed():
            return (connection.user.is_admin and not getattr(connection, "closed", False)
                    and (name != "subscribe" or mid in connection.subscriptions))

        if name == "subscribe":
            if client in worker.clients:
                connection.send_error(mid, "conflict", "Avslutt det gamle abonnementet først.")
                return
            def stop():
                if worker.clients.get(client, (None, None))[1] is send:
                    hass.async_create_task(worker.disconnect(client))
            connection.subscriptions[mid] = stop
            connection.send_result(mid)
            def send(data):
                if mid in connection.subscriptions:
                    connection.send_message(websocket_api.event_message(mid, data))
            result = await worker.request(client, connection.user.id, allowed, name, send=send)
            if "code" in result:
                send(result)
            return
        if name not in ("hello", "inspect") and client not in worker.clients:
            connection.send_error(mid, "unavailable", "Vent på en aktiv tilkobling.")
            return
        result = await worker.request(client, connection.user.id, allowed, name, msg.get("payload"))
        connection.send_result(mid, result)
    return handle
