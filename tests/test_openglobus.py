import re

import pandas as pd

from ui.openglobus import _build_openglobus_html, _normalise_records

RECORD = {
    "name": "Angsi",
    "latitude": 4.3,
    "longitude": 103.1,
    "value": 120,
    "value_label": "RF Gap",
    "details": {"Status": "Candidate"},
}


def _html(**kwargs):
    return _build_openglobus_html([RECORD], title="Field Opportunity", subtitle="OpenGlobus", **kwargs)


def test_openglobus_normalises_map_records():
    frame = pd.DataFrame(
        {
            "Latitude": [4.3, "bad"],
            "Longitude": [103.1, 103.2],
            "Field": ["Angsi", "Invalid"],
            "Value": [5, 2],
            "Status": ["Candidate", "Historical"],
        }
    )

    records = _normalise_records(
        frame,
        latitude="Latitude",
        longitude="Longitude",
        name="Field",
        value="Value",
        value_label="RF Gap",
        detail_columns=[("Status", "Status")],
    )

    assert len(records) == 1
    assert records[0]["name"] == "Angsi"
    assert records[0]["value"] == 5.0
    assert records[0]["details"]["Status"] == "Candidate"


def test_openglobus_html_uses_proven_earth_configuration():
    html = _html()

    assert "new OG.Globe({" in html
    assert "new OG.GlobusRgbTerrain()" in html
    assert "new OG.OpenStreetMap(" in html
    assert "layers: [osm]" in html
    assert "resourcesSrc:" in html
    assert "fontsSrc:" in html
    # OpenGlobus 0.28.7 only draws once started explicitly.
    assert "globe.start();" in html
    # Safest WebGL pipeline.
    assert "msaa: 0" in html
    assert "deferredDisabled: true" in html


def test_openglobus_html_has_multi_host_loader_with_readable_failure():
    html = _html()

    assert "assetCandidates" in html
    assert "cdn.jsdelivr.net/npm/@openglobus/og@0.28.7" in html
    assert "unpkg.com/@openglobus/og@0.28.7" in html
    assert "sandbox.openglobus.org/external/og/lib/og.es.js" in html
    assert "All OpenGlobus asset hosts failed." in html
    assert 'stylesheet.rel = "stylesheet"' in html
    assert '<link rel="stylesheet" href="https://<scrubbed-url-domain>' not in html
    # A host that answers with an incomplete bundle must be rejected.
    assert "REQUIRED_EXPORTS" in html
    assert "bundle is missing" in html


def test_openglobus_classes_are_never_referenced_out_of_scope():
    """Regression: 'OpenGlobus failed to start - Entity is not defined'.

    Entity/LonLat were destructured inside boot() but used by renderLayer(),
    flyToRecord() and the reset button at module scope. They must only be
    read from the module-scope OG object.
    """
    html = _html()
    script = re.search(r'<script type="module">(.*)</script>', html, re.S).group(1)

    assert re.search(r"\bnew Entity\(", script) is None
    assert re.search(r"\bnew LonLat\(", script) is None
    assert re.search(r"const\s*\{[^}]*\b(Entity|LonLat)\b[^}]*\}\s*=", script) is None
    assert "new OG.Entity(" in script
    assert "new OG.LonLat(" in script


def test_openglobus_html_has_click_to_detail_behaviour():
    html = _build_openglobus_html(
        [
            {
                "name": "Angsi",
                "latitude": 4.3,
                "longitude": 103.1,
                "value": 1,
                "value_label": "Records",
                "details": {},
            }
        ],
        title="Challenge Landscape",
        subtitle="Details",
    )

    assert 'renderer.events.on("lclick"' in html
    assert "Fly to location" in html
    assert "renderDetails(picked.properties)" in html
