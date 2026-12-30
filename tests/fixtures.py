"""Common paths for disposable integration tests."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "custom_components"), str(ROOT / "tools")]
IPL = (HERE / "ipl-1.0.json").read_bytes()
NOW = 1_800_000_000_000
