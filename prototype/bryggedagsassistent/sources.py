"""Development-only source reader. Excluded from the isolated package."""
from pathlib import Path
import json

import yaml


def sources():
    folder = Path(__file__).resolve().parents[2] / "spec"
    def read(name):
        return (folder / name).read_text("utf8")

    return dict(models=json.loads(read("contracts.schema.json"))["$defs"],
                p1=yaml.safe_load(read("p1.yaml")),
                checks=yaml.safe_load(read("controls.yaml"))["checks"],
                ddl=read("storage.sql"))
