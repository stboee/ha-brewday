"""Thin HA transport. No raw files on the public panel path."""
from aiohttp import web
import probatio as schema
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
        # Store one opaque identity per handshake. HA invokes the registered
        # callbacks at disconnect, even if subscribe has not yet been called.
        key = (DOMAIN, "hello")
        if name == "hello":
            prior = connection.subscriptions.get(key)
            if prior:
                prior.release()
                prior()

            def release():
                # Only called explicitly on replacement or unload. HA itself
                # deletes keys when invoking its normal disconnect callbacks.
                if connection.subscriptions.get(key) is detach:
                    connection.subscriptions.pop(key)
                    if detach.active is not None:
                        connection.subscriptions.pop(detach.active, None)
                state["bindings"].discard(detach)

            def detach():
                state["bindings"].discard(detach)
                worker.clients.pop(detach, None)
                if not worker.closed:
                    hass.async_create_task(worker.disconnect(detach))
            detach.active = None
            detach.release = release
            state.setdefault("bindings", set()).add(detach)
            connection.subscriptions[key] = detach
        client = connection.subscriptions.get(key)
        if client is None:
            connection.send_error(mid, "version", "Start med et nytt håndtrykk.")
            return
        actor = connection.user.id
        subscription = worker.clients.get(client)

        def allowed():
            if (connection.subscriptions.get(key) is not client or not connection.user
                    or connection.user.id != actor or not connection.user.is_admin):
                return False
            if name == "subscribe":
                return connection.subscriptions.get(mid) is stop
            if name == "hello":
                return True
            # ActiveConnection has no public 'closed' flag. HA removes the callback
            # on unsubscribe, token revocation and disconnect. Bind to this stream.
            return (subscription is not None and worker.clients.get(client) is subscription
                    and subscription[0]())

        if name == "subscribe":
            if client.active is not None:
                connection.send_error(mid, "conflict", "Avslutt det gamle abonnementet først.")
                return
            def stop():
                if connection.subscriptions.get(key) is client and client.active == mid:
                    client.active = None
                    # Invalidate the stream now; cleanup runs in the ordered queue.
                    worker.clients.pop(client, None)
                    if not worker.closed:
                        hass.async_create_task(worker.disconnect(client))
            client.active = mid
            connection.subscriptions[mid] = stop
            connection.send_result(mid)
            def send(data):
                if mid in connection.subscriptions:
                    connection.send_message(websocket_api.event_message(mid, data))
            result = await worker.request(client, actor, allowed, name, send=send)
            if "code" in result:
                send(result)
            return
        if name != "hello" and subscription is None:
            connection.send_error(mid, "unavailable", "Vent på en aktiv tilkobling.")
            return
        result = await worker.request(client, actor, allowed, name, msg.get("payload"))
        connection.send_result(mid, result)
    return handle
