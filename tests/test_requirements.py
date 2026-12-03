from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _pins():
    pins = {}
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if "==" in line:
            name, version = line.split("==", 1)
            pins[name.strip().lower()] = version.strip()
    return pins


def test_altair_pin_supports_python_313():
    """altair 5.4.x imports the stdlib TypedDict on Python 3.13, which has no
    ``closed=`` support, so every chart fails with
    "_TypedDictMeta.__new__() got an unexpected keyword argument 'closed'".
    Fixed in altair 5.5.0.
    """
    version = _pins()["altair"]
    major, minor = (int(part) for part in version.split(".")[:2])
    assert (major, minor) >= (5, 5)
