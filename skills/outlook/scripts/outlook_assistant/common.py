import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class OutlookError(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def now():
    return datetime.now(timezone.utc).isoformat()


def dumps(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def fingerprint(value):
    return hashlib.sha256(dumps(value).encode("utf-8")).hexdigest()


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        raise OutlookError("invalid_json", "Cannot read valid JSON from the supplied file.") from None


def validate(value, name):
    from jsonschema import Draft202012Validator, FormatChecker
    schema = read_json(ROOT / "schemas" / (name + ".json"))
    errors = sorted(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(value),
                    key=lambda e: str(list(e.absolute_path)))
    if errors:
        # Do not echo arbitrary payloads (which may contain sensitive text).
        e = errors[0]
        raise OutlookError("validation", f"{name}: invalid field at /{'/'.join(map(str, e.absolute_path))} ({e.validator}).")


def load_config(path):
    config = read_json(path)
    validate(config, "settings")
    if config["token_provider"] and config["http_adapter"]:
        raise OutlookError("configuration", "Choose either http_adapter or token_provider, not both.")
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    try:
        ZoneInfo(config["timezone"])
    except ZoneInfoNotFoundError:
        raise OutlookError("timezone", "Unknown timezone; install tzdata on Windows.") from None
    data = Path(config["data_dir"]).expanduser()
    if not data.is_absolute():
        raise OutlookError("configuration", "data_dir must be an absolute approved path outside the repository.")
    data = data.resolve()
    if data == ROOT or ROOT in data.parents:
        raise OutlookError("configuration", "Runtime data must be outside the skill directory.")
    config["data_dir"] = str(data)
    return config
