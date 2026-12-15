"""One bounded, non-blocking gateway for HA and the isolated browser tests."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from .contracts import Fault
from .service import Service


class Worker:
    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="brewday")
        self.service = None
        self.pending = 0
        self.closed = False
        self.lock = asyncio.Lock()
        self.clients = {}
        self.timer = None

    async def work(self, fn, *args, **kwargs):
        return await asyncio.get_running_loop().run_in_executor(self.pool, partial(fn, *args, **kwargs))

    async def open(self, path, **options):
        self.service = await self.work(Service, path, **options)
        self.schedule()

    def schedule(self):
        if self.timer is None and self.service.current and self.service.safe and not self.closed:
            self.timer = asyncio.create_task(self.pulse())

    async def pulse(self):
        try:
            while self.service.current and self.service.safe and not self.closed:
                await asyncio.sleep(1)
                async with self.lock:
                    if not self.closed:
                        await self.work(self.service.tick)
                        await self.broadcast()
        finally:
            self.timer = None
            self.schedule()

    async def broadcast(self):
        for client, (allowed, send) in list(self.clients.items()):
            if not allowed():
                self.clients.pop(client, None)
                await self.work(self.service.disconnect, client)
                continue
            try:
                snapshot = await self.work(self.service.snapshot, client)
                if client in self.clients and allowed():
                    send(snapshot)
            except (Fault, ConnectionError, RuntimeError):
                self.clients.pop(client, None)
                await self.work(self.service.disconnect, client)

    async def request(self, client, actor, allowed, op, data=None, send=None):
        if self.closed or self.pending >= 16:
            return Fault("unavailable", "Tjenesten er opptatt. Vent og kontroller status.").error
        self.pending += 1
        try:
            async with self.lock:
                if self.closed:
                    return Fault("unavailable", "Tjenesten er stoppet.").error
                before = self.service.generation
                connected = lambda: not self.closed and allowed()
                result = await self.work(self.service.call, client, actor, allowed(), op, data, connected)
                if not connected():
                    self.clients.pop(client, None)
                    await self.work(self.service.disconnect, client)
                    return Fault("forbidden", "Ingen tilgang.").error
                if op == "hello":
                    self.clients.pop(client, None)
                if op == "subscribe" and send and "stream_seq" in result:
                    self.clients[client] = (allowed, send)
                    send(result)
                if before != self.service.generation or op == "inspect":
                    self.schedule()
                    await self.broadcast()
                return result
        finally:
            self.pending -= 1

    async def disconnect(self, client):
        self.clients.pop(client, None)
        async with self.lock:
            if not self.closed:
                await self.work(self.service.disconnect, client)

    async def shutdown(self):
        self.closed = True
        self.clients.clear()
        if self.timer:
            self.timer.cancel()
            await asyncio.gather(self.timer, return_exceptions=True)
        async with self.lock:
            if self.service:
                await self.work(self.service.close)
            self.pool.shutdown(wait=False, cancel_futures=True)
