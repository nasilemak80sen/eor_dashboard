"""Environment compatibility layer for EOR Atlas.

Altair (used by the Candidates analytics and the charts) declares ``TypedDict``
classes with ``closed=True`` (PEP 728). Until Python 3.15 that keyword exists
only in ``typing_extensions`` (>= 4.10), but some Altair releases import
``TypedDict`` from the standard library:

* altair 5.4.x on Python 3.13
* altair 5.5.x on Python 3.14

which fails with::

    TypeError: _TypedDictMeta.__new__() got an unexpected keyword argument 'closed'

``altair_environment_problem()`` imports Altair once per process while
``typing.TypedDict`` temporarily points at the ``typing_extensions``
implementation, then puts the original back. Nothing else is changed, so
charts, data and engineering logic are untouched. If Altair still cannot be
loaded, a short actionable message is returned for the UI.
"""

from __future__ import annotations

import contextlib
import functools
import importlib.metadata as importlib_metadata
import sys
from dataclasses import dataclass
from typing import Callable, Iterator


@dataclass(frozen=True)
class EnvironmentProblem:
    """A problem the user can fix, with the exact command to run."""

    summary: str
    command: str


@contextlib.contextmanager
def typeddict_with_closed_support() -> Iterator[None]:
    """Temporarily make ``typing.TypedDict`` accept ``closed=True``.

    Modules imported inside the ``with`` block that do
    ``from typing import TypedDict`` receive the ``typing_extensions`` version.
    The original is always restored, even if the import fails.
    """
    import typing

    try:
        import typing_extensions
    except ImportError:  # pragma: no cover - typing_extensions ships with Streamlit
        yield
        return

    original = typing.TypedDict
    typing.TypedDict = typing_extensions.TypedDict  # type: ignore[misc]
    try:
        yield
    finally:
        typing.TypedDict = original  # type: ignore[misc]


def _installed_version(name: str) -> str:
    try:
        return importlib_metadata.version(name)
    except importlib_metadata.PackageNotFoundError:
        return "not installed"


def describe_problem(exc: BaseException) -> EnvironmentProblem:
    python = sys.version.split()[0]
    summary = (
        f"Charts are unavailable because Altair could not be loaded "
        f"({type(exc).__name__}: {exc}). "
        f"This process runs Python {python} with altair "
        f"{_installed_version('altair')} and typing_extensions "
        f"{_installed_version('typing_extensions')}. "
        f"Install the requirements into the same Python that runs Streamlit, "
        f"then restart it."
    )
    command = f'"{sys.executable}" -m pip install -r requirements.txt'
    return EnvironmentProblem(summary=summary, command=command)


def _import_altair() -> None:
    import altair as alt
    import pandas as pd

    # Build one tiny chart so lazily imported Altair modules load inside the
    # same compatibility window.
    alt.Chart(pd.DataFrame({"x": [1]})).mark_point().encode(x="x:Q").to_dict()


def _check(importer: Callable[[], None]) -> EnvironmentProblem | None:
    try:
        with typeddict_with_closed_support():
            importer()
    except Exception as exc:  # noqa: BLE001 - any failure here is user-facing
        return describe_problem(exc)
    return None


@functools.lru_cache(maxsize=1)
def altair_environment_problem() -> EnvironmentProblem | None:
    """Load Altair once; return ``None`` when charts are available."""
    return _check(_import_altair)
