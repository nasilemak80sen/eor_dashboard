"""Guards the Altair / typing.TypedDict compatibility layer.

Regression: on Python 3.13 (altair 5.4.x) and Python 3.14 (altair 5.5.x) every
chart failed with
    TypeError: _TypedDictMeta.__new__() got an unexpected keyword argument 'closed'
because Altair imported the standard-library TypedDict, which only supports
``closed=`` from Python 3.15.
"""

import importlib
import sys
import typing

import pytest

from ui import env_check

# Captured at import time, before any test opens a compatibility window, so a
# window that fails to restore typing.TypedDict cannot hide itself.
STDLIB_TYPEDDICT = typing.TypedDict

LIBRARY_SOURCE = (
    "from typing import TypedDict\n"
    "\n"
    "class Options(TypedDict, closed=True, total=False):\n"
    "    name: str\n"
)


@pytest.fixture()
def closed_typeddict_library(tmp_path, monkeypatch):
    """A tiny module that declares a closed TypedDict exactly like Altair does."""
    (tmp_path / "closed_td_lib.py").write_text(LIBRARY_SOURCE, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    sys.modules.pop("closed_td_lib", None)
    yield "closed_td_lib"
    sys.modules.pop("closed_td_lib", None)


def test_premise_stdlib_typeddict_rejects_closed_before_python_315(closed_typeddict_library):
    if sys.version_info >= (3, 15):
        pytest.skip("typing.TypedDict supports closed= from Python 3.15")
    with pytest.raises(TypeError, match="closed"):
        importlib.import_module(closed_typeddict_library)


def test_library_with_closed_typeddict_imports_inside_the_compat_window(closed_typeddict_library):
    with env_check.typeddict_with_closed_support():
        module = importlib.import_module(closed_typeddict_library)
    assert module.Options(name="x") == {"name": "x"}


def test_compat_window_restores_typing_typeddict():
    with env_check.typeddict_with_closed_support():
        import typing_extensions

        assert typing.TypedDict is typing_extensions.TypedDict
    assert typing.TypedDict is STDLIB_TYPEDDICT


def test_compat_window_restores_typing_typeddict_after_an_error():
    with pytest.raises(RuntimeError):
        with env_check.typeddict_with_closed_support():
            raise RuntimeError("import failed")
    assert typing.TypedDict is STDLIB_TYPEDDICT


def test_importing_altair_leaves_typing_untouched():
    env_check.altair_environment_problem.cache_clear()
    env_check.altair_environment_problem()
    assert typing.TypedDict is STDLIB_TYPEDDICT


def test_check_returns_none_when_import_succeeds():
    assert env_check._check(lambda: None) is None


def test_check_reports_an_actionable_message_when_import_fails():
    def broken():
        raise TypeError("_TypedDictMeta.__new__() got an unexpected keyword argument 'closed'")

    problem = env_check._check(broken)

    assert problem is not None
    assert "closed" in problem.summary
    assert sys.version.split()[0] in problem.summary
    assert "altair" in problem.summary
    assert "typing_extensions" in problem.summary
    assert sys.executable in problem.command
    assert "pip install -r requirements.txt" in problem.command


def test_real_altair_loads_and_builds_a_chart():
    env_check.altair_environment_problem.cache_clear()
    assert env_check.altair_environment_problem() is None

    import altair as alt
    import pandas as pd

    frame = pd.DataFrame({"x": [1, 2, 3], "y": [3, 1, 2], "g": ["a", "b", "a"]})
    spec = (
        alt.Chart(frame)
        .mark_circle()
        .encode(x="x", y="y", color="g", tooltip=["x", "y"])
        .interactive()
        .to_dict()
    )
    assert spec["mark"]


def test_entry_point_loads_altair_before_importing_pages():
    """eor_atlas imports hybrid_app and every page at module level, so the
    compatibility layer must run before them."""
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "src" / "eor_atlas.py").read_text(encoding="utf-8")
    guard = source.index("altair_environment_problem()")
    assert guard < source.index("import hybrid_app as engine")
    assert guard < source.index("from pages_ui import")


def test_app_shell_shows_the_environment_problem_banner():
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "src" / "ui" / "app_shell.py").read_text(encoding="utf-8")
    assert "altair_environment_problem" in source
    assert "st.error(problem.summary" in source
    assert "st.code(problem.command" in source
