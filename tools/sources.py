"""Translate authoritative design files to the exact runtime document."""
from pathlib import Path
import json
import argparse

import yaml


def sources():
    folder = Path(__file__).resolve().parents[1] / "spec"
    def read(name):
        return (folder / name).read_text("utf8")

    return dict(models=json.loads(read("contracts.schema.json"))["$defs"],
                p1=yaml.safe_load(read("p1.yaml")),
                checks=yaml.safe_load(read("controls.yaml"))["checks"],
                ddl=read("storage.sql"))


def generate(write=False):
    target = Path(__file__).resolve().parents[1] / "custom_components/bryggedagsassistent/runtime.json"
    data = json.dumps(sources(), ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":")).encode("utf8") + b"\n"
    if write:
        target.write_bytes(data)
    if not target.is_file() or target.read_bytes() != data:
        raise ValueError("Regenerer runtime.json med python3 tools/sources.py --write")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    generate(parser.parse_args().write)
