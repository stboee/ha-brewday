"""Private stdio channel: isolated panel test process, no socket or HA."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from test_runtime import IPL, NOW, Service

with TemporaryDirectory() as folder:
    path = Path(folder) / "isolated.sqlite"
    now = NOW
    opts = dict(clock=lambda: now, monotonic=lambda: now)
    engine = Service(path, create=True, **opts)
    try:
        for line in sys.stdin:
            name, data = json.loads(line)
            if name == "advance":
                now += data
                engine.tick()
                response = engine.snapshot("client")
            elif name == "restart":
                now += data
                engine.close()
                engine = Service(path, **opts)
                response = True
            else:
                response = engine.call("client", "admin", True, name, IPL if name == "import" else data)
            print(json.dumps(response), flush=True)
    finally:
        engine.close()
