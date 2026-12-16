"""Load the pinned AP4b sources on the worker thread, never on HA's event loop."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator, validators

DOMAIN = "bryggedagsassistent"
NAME = "Brew Day Assistant"
SIDEBAR_ICON = "mdi:hops"
VERSION = "2026.12.16.1"
ROOT = Path(__file__).parent
STRICT = validators.extend(Draft202012Validator, type_checker=(
    Draft202012Validator.TYPE_CHECKER.redefine("integer", lambda _, v: type(v) is int)))


def sidebar_title(language):
    """HA registers one sidebar label for the whole installation."""
    return "Bryggedag" if language.split("-")[0] in ("nb", "nn", "no") else "Brew Day"


class Fault(Exception):
    def __init__(self, code, message, path=None):
        super().__init__(message)
        self.error = dict(code=code, path=path, message=message, sheet=None, row=None, column=None)


def require(condition, message, path=None, code="invalid"):
    if not condition:
        raise Fault(code, message, path)


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":")).encode("utf8")


class Contracts:
    def __init__(self):
        bundle = ROOT / "runtime.json"
        data = json.loads(bundle.read_bytes())
        self.ddl = data["ddl"]
        self.rules = data["checks"]
        self.spec = spec = data["p1"]
        self.routes = {route[0]: route[1:3] for route in spec["routes"]}
        self.validators = {name: STRICT({"$defs": data["models"], "$ref": "#/$defs/" + name})
                           for name in data["models"]}

    def validate(self, key, obj):
        if key == "-":
            require(obj is None, "Uventet innhold.")
        elif key.endswith("[]"):
            require(type(obj) is list, "Forventet liste.")
            for item in obj:
                self.validate(key[:-2], item)
        else:
            problem = next(self.validators[key].iter_errors(obj), None)
            if problem:
                location = problem.json_path
                limit = problem.validator_value if problem.validator == "maxLength" else None
                message = (f"{len(problem.instance)} tegn, grensen er {limit}." if limit else
                           f"Kontroller felt, type og verdi i {key} ({problem.validator}).")
                raise Fault("invalid", message, location)
        return obj
