"""Executes the generated OpenGlobus page script against a mock OpenGlobus.

No browser or WebGL is needed - only Node.js (present on GitHub runners).
It catches the class of bug a string assertion cannot: a ReferenceError at
runtime, a failing CDN fallback, or a click/reset handler that throws.
"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ui.openglobus import _build_openglobus_html

HARNESS = Path(__file__).parent / "js" / "openglobus_harness.js"


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
def test_openglobus_page_script_runs_without_reference_errors(tmp_path):
    html = _build_openglobus_html(
        [
            {"name": "Angsi", "latitude": 4.3, "longitude": 103.1, "value": 120,
             "value_label": "CR", "details": {"Field": "Angsi"}},
            {"name": "Tapis", "latitude": 5.1, "longitude": 104.0, "value": None,
             "value_label": "CR", "details": {}},
        ],
        title="T",
        subtitle="S",
        show_labels=False,
    )
    script = re.search(r'<script type="module">(.*)</script>', html, re.S).group(1)
    # Replace the browser-only dynamic import with the harness's mock loader.
    script = script.replace("import(candidate.js)", "globalThis.__mock(candidate.js)")
    script_path = tmp_path / "page_script.js"
    script_path.write_text(script, encoding="utf-8")

    result = subprocess.run(
        ["node", str(HARNESS), str(script_path)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "FAIL" not in result.stdout, result.stdout
    assert result.stdout.count("PASS") >= 9, result.stdout
