"""The object response strength for newly started village histories."""

import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from object_world import DEFAULT_GAIN


SETTING = Path(__file__).resolve().parent / "results" / "object-response.json"


def validate_gain(value):
    if type(value) not in (int, float) or not 0 <= value <= 2 or not math.isfinite(value):
        raise ValueError("Object influence must be a finite number between 0 and 2")
    return float(value)


def load_gain(path=None):
    try:
        record = json.loads(Path(path or SETTING).read_bytes())
    except FileNotFoundError:
        return DEFAULT_GAIN
    if not isinstance(record, dict) or record.get("version") != 1:
        raise ValueError("Unknown village object calibration format")
    return validate_gain(record.get("gain"))


def resolve_gain(value=None):
    return load_gain() if value is None else validate_gain(value)


def save_calibration(path, record):
    """Publish a whole JSON record so a simultaneous launch sees one complete version."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8")
    try:
        with temp:
            json.dump(record, temp, indent=2, allow_nan=False)
            temp.write("\n")
        os.replace(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)
