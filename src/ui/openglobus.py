"""Reusable OpenGlobus 3D globe renderer for EOR Atlas.

Streamlit supplies the records; the browser iframe renders the interactive
globe. The renderer combines two things that were previously split across
branches:

* the proven globe setup (OpenStreetMap imagery, RGB terrain, safe WebGL
  pipeline and an explicit ``globe.start()``), and
* a resilient loader that tries several CDN hosts, verifies the module really
  exposes the classes we need, and reports a readable error if none works.

Every OpenGlobus class used after loading (``Entity``, ``LonLat`` ...) is read
from the module-scope ``OG`` object, so helper functions such as
``renderLayer`` and ``flyToRecord`` can never hit "X is not defined".
"""

from __future__ import annotations

import json
from typing import Any, Iterable, Mapping, Sequence

import pandas as pd
import streamlit.components.v1 as components


OPEN_GLOBUS_VERSION = "0.28.7"

# External hosts can be blocked by corporate proxies, browser policy, or DNS
# filtering. Keep more than one known distribution endpoint and select the
# first one that the Streamlit iframe can actually import.
OPEN_GLOBUS_CANDIDATES = [
    {
        "name": "jsDelivr",
        "js": f"https://<scrubbed-url-domain>/npm/@openglobus/og@%7BOPEN_GLOBUS_VERSION%7D/lib/og.es.js",
        "css": f"https://<scrubbed-url-domain>/npm/@openglobus/og@%7BOPEN_GLOBUS_VERSION%7D/lib/og.css",
        "resources": f"https://<scrubbed-url-domain>/npm/@openglobus/og@%7BOPEN_GLOBUS_VERSION%7D/lib/res",
        "fonts": f"https://<scrubbed-url-domain>/npm/@openglobus/og@%7BOPEN_GLOBUS_VERSION%7D/lib/res/fonts",
        "skybox": f"https://<scrubbed-url-domain>/npm/@openglobus/og@%7BOPEN_GLOBUS_VERSION%7D/lib/res/skybox/",
    },
    {
        "name": "unpkg",
        "js": f"https://<scrubbed-url-domain>/@openglobus/og@%7BOPEN_GLOBUS_VERSION%7D/lib/og.es.js",
        "css": f"https://<scrubbed-url-domain>/@openglobus/og@%7BOPEN_GLOBUS_VERSION%7D/lib/og.css",
        "resources": f"https://<scrubbed-url-domain>/@openglobus/og@%7BOPEN_GLOBUS_VERSION%7D/lib/res",
        "fonts": f"https://<scrubbed-url-domain>/@openglobus/og@%7BOPEN_GLOBUS_VERSION%7D/lib/res/fonts",
        "skybox": f"https://<scrubbed-url-domain>/@openglobus/og@%7BOPEN_GLOBUS_VERSION%7D/lib/res/skybox/",
    },
    {
        "name": "OpenGlobus sandbox",
        "js": "https://<scrubbed-url-domain>/external/og/lib/og.es.js",
        "css": "https://<scrubbed-url-domain>/external/og/lib/og.css",
        "resources": "https://<scrubbed-url-domain>/external/og/lib/res",
        "fonts": "https://<scrubbed-url-domain>/external/og/lib/res/fonts",
        "skybox": "https://<scrubbed-url-domain>/external/og/lib/res/skybox/",
    },
]

# Retained for compatibility with callers/tests that referenced the original
# single-endpoint constants.
OPEN_GLOBUS_JS = OPEN_GLOBUS_CANDIDATES[0]["js"]
OPEN_GLOBUS_CSS = OPEN_GLOBUS_CANDIDATES[0]["css"]
OPEN_GLOBUS_RESOURCES = OPEN_GLOBUS_CANDIDATES[0]["resources"]
OPEN_GLOBUS_FONTS = OPEN_GLOBUS_CANDIDATES[0]["fonts"]
OPEN_GLOBUS_SKYBOX = OPEN_GLOBUS_CANDIDATES[0]["skybox"]


def _safe_float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if pd.notna(number) else None


def _safe_text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    try:
        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass
    return str(value).strip()


def _normalise_records(
    dataframe: pd.DataFrame,
    *,
    latitude: str,
    longitude: str,
    name: str,
    value: str | None = None,
    value_label: str = "Value",
    detail_columns: Sequence[tuple[str, str]] = (),
) -> list[dict[str, Any]]:
    if dataframe is None or dataframe.empty:
        return []

    required = {latitude, longitude, name}
    missing = sorted(required.difference(dataframe.columns))
    if missing:
        raise ValueError(
            f"OpenGlobus data is missing required columns: {', '.join(missing)}"
        )

    records: list[dict[str, Any]] = []
    for _, row in dataframe.iterrows():
        lat = _safe_float(row.get(latitude))
        lon = _safe_float(row.get(longitude))
        label = _safe_text(row.get(name))
        if lat is None or lon is None or not label:
            continue

        magnitude = _safe_float(row.get(value)) if value else None
        details: dict[str, str] = {}
        for display_label, column in detail_columns:
            details[display_label] = _safe_text(row.get(column), "—")

        records.append(
            {
                "name": label,
                "latitude": lat,
                "longitude": lon,
                "value": magnitude,
                "value_label": value_label,
                "details": details,
            }
        )
    return records


def _build_openglobus_html(
    records: Iterable[Mapping[str, Any]],
    *,
    title: str,
    subtitle: str,
    height: int = 560,
    center_lat: float = 4.2,
    center_lon: float = 102.0,
    camera_height: float = 11000000,
    show_labels: bool = True,
) -> str:
    safe_height = max(520, int(height))
    record_list = [dict(record) for record in records]
    payload = json.dumps(record_list, ensure_ascii=False, separators=(",", ":")).replace(
        "</", "<\\/"
    )

    template = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
html,body{width:100%;height:100%;margin:0;padding:0;overflow:hidden;background:transparent;font-family:Inter,Arial,sans-serif}
#shell{position:relative;width:100%;height:__HEIGHT__px;min-height:520px;overflow:hidden;border-radius:16px;background:radial-gradient(circle at 50% 42%,#ffffff 0%,#edf5f5 60%,#dfeaec 100%);box-shadow:inset 0 0 0 1px rgba(18,47,53,.08)}
#globus{position:absolute;inset:0;width:100%;height:100%}
#hud{position:absolute;left:16px;top:14px;z-index:40;padding:10px 13px;border-radius:11px;background:rgba(255,255,255,.9);backdrop-filter:blur(9px);box-shadow:0 6px 22px rgba(18,47,53,.12);color:#183238;pointer-events:none}
#hud .title{font-size:13px;font-weight:750}.subtitle{margin-top:3px;font-size:10px;color:#63767a;max-width:520px}
#status{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);z-index:60;max-width:min(520px,calc(100% - 40px));padding:12px 16px;border-radius:10px;background:rgba(255,255,255,.96);box-shadow:0 8px 28px rgba(18,47,53,.18);font-size:13px;color:#183238;word-break:break-word}
#status.hidden{display:none}
#details{position:absolute;right:16px;top:16px;z-index:50;width:min(330px,calc(100% - 32px));max-height:calc(100% - 32px);overflow:auto;box-sizing:border-box;padding:14px;border-radius:13px;background:rgba(255,255,255,.95);backdrop-filter:blur(10px);box-shadow:0 10px 30px rgba(18,47,53,.18);color:#183238;display:none}
#details.visible{display:block}
#details .close{float:right;border:0;background:transparent;cursor:pointer;font-size:20px;color:#52676b}
#details h3{margin:0 30px 3px 0;font-size:17px}
.muted{font-size:10px;color:#63767a}
.kpi{margin:12px 0 10px;padding:10px;border-radius:10px;background:#f5f7f9}
.kpi strong{font-size:19px}.detail-row{padding:7px 0;border-top:1px solid #e7eeee;font-size:11px;line-height:1.35}.detail-label{color:#63767a}.detail-value{font-weight:650;color:#183238}
#controls{position:absolute;left:16px;bottom:16px;z-index:45;display:flex;gap:7px;padding:8px;border-radius:11px;background:rgba(255,255,255,.9);backdrop-filter:blur(8px);box-shadow:0 8px 25px rgba(18,47,53,.13)}
#controls button{border:1px solid #d4e0e2;border-radius:8px;padding:7px 10px;background:#fff;color:#183238;font-size:10px;font-weight:700;cursor:pointer}
#controls button:hover{border-color:#00a19c}
#attribution{position:absolute;right:11px;bottom:9px;z-index:40;padding:4px 7px;border-radius:6px;background:rgba(255,255,255,.7);color:#556a6e;font-size:8px}
#attribution a{color:#37666b;text-decoration:none}
@media(max-width:700px){#details{width:calc(100% - 32px);max-height:47%;top:auto;bottom:64px}#attribution{display:none}}
</style>
</head>
<body>
<div id="shell">
  <div id="globus"></div>
  <div id="hud">
    <div class="title">🌍 __TITLE__</div>
    <div class="subtitle">__SUBTITLE__</div>
  </div>
  <div id="status">Loading 3D Earth…</div>
  <div id="details">
    <button class="close" id="closeDetails">×</button>
    <h3 id="detailName">Selected record</h3>
    <div class="muted" id="detailValue"></div>
    <div class="kpi"><strong id="detailLatLon">—</strong><div class="muted">latitude / longitude</div></div>
    <div id="detailRows"></div>
    <button id="flyTo" style="width:100%;margin-top:10px;padding:8px;border:1px solid #00a19c;border-radius:8px;background:#00a19c;color:#fff;font-weight:700;cursor:pointer">📍 Fly to location</button>
  </div>
  <div id="controls">
    <button id="resetView">↺ Reset globe</button>
    <button id="closeDetailControl">× Close detail</button>
  </div>
  <div id="attribution">OpenGlobus · © OpenStreetMap contributors · EOR Atlas</div>
</div>

<script type="module">
const records = __PAYLOAD__;
const assetCandidates = __ASSET_CANDIDATES__;
const REQUIRED_EXPORTS = ["Globe", "GlobusRgbTerrain", "OpenStreetMap", "Vector", "Entity", "LonLat"];
const LOAD_TIMEOUT_MS = 15000;

const status = document.getElementById("status");
const details = document.getElementById("details");
const detailName = document.getElementById("detailName");
const detailValue = document.getElementById("detailValue");
const detailLatLon = document.getElementById("detailLatLon");
const detailRows = document.getElementById("detailRows");

// Module-scope state. OG holds the loaded OpenGlobus classes so that every
// helper below (renderLayer, flyToRecord, reset ...) can reach Entity/LonLat.
let OG = null;
let globe = null;
let markerLayer = null;
let selectedRecord = null;

const center = {lat: __CENTER_LAT__, lon: __CENTER_LON__, height: __CAMERA_HEIGHT__};
const showLabels = __SHOW_LABELS__;

const markerMaxValue = records.reduce((maxValue, record) => {
  const number = Number(record.value);
  return Number.isFinite(number) && number > maxValue ? number : maxValue;
}, 1);

function escapeHtml(value){
  return String(value).replace(/[&<>"']/g, ch => ({
    "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#039;"
  }[ch]));
}

function formatValue(value){
  if(value === null || value === undefined || value === "") return "—";
  const number = Number(value);
  return Number.isFinite(number)
    ? number.toLocaleString(undefined,{maximumFractionDigits:2})
    : String(value);
}

function markerSvg(value, selected){
  const numeric = Number(value);
  const ratio = Number.isFinite(numeric)
    ? Math.sqrt(Math.max(numeric,0))/Math.sqrt(markerMaxValue)
    : .35;
  const radius = 8 + Math.max(.18,Math.min(1,ratio))*12;
  const size = Math.ceil(radius*2+10);
  const fill = selected ? "#20419A" : "#00A19C";
  const cx = size/2;
  const cy = radius+5;
  const svg =
    '<svg xmlns="http://<scrubbed-url-domain>/2000/svg" width="'+size+'" height="'+size+'" viewBox="0 0 '+size+' '+size+'">'+
    '<circle cx="'+cx+'" cy="'+cy+'" r="'+radius+'" fill="'+fill+'" fill-opacity=".94" stroke="#fff" stroke-width="3"/>'+
    '<circle cx="'+cx+'" cy="'+cy+'" r="'+Math.max(3,radius*.28)+'" fill="#fff"/></svg>';
  return "data:image/svg+xml;charset=utf-8,"+encodeURIComponent(svg);
}

function renderDetails(record){
  selectedRecord = record;
  detailName.textContent = record.name;
  detailValue.textContent = record.value === null ? "" : String(record.value_label || "Value") + ": " + formatValue(record.value);
  detailLatLon.textContent = Number(record.latitude).toFixed(4) + " / " + Number(record.longitude).toFixed(4);
  detailRows.innerHTML = Object.entries(record.details || {}).map(([label,value]) =>
    '<div class="detail-row"><span class="detail-label">'+escapeHtml(label)+': </span><span class="detail-value">'+escapeHtml(value || "—")+'</span></div>'
  ).join("");
  details.classList.add("visible");
  renderLayer();
}

function renderLayer(){
  if(!OG || !markerLayer) return;
  const entities = records.map(record => {
    const selected = selectedRecord &&
      selectedRecord.name === record.name &&
      selectedRecord.latitude === record.latitude &&
      selectedRecord.longitude === record.longitude;
    const valueText = record.value === null ? "" : " · " + formatValue(record.value);
    const entityOptions = {
      name: record.name,
      lonlat: [record.longitude,record.latitude],
      billboard: {src: markerSvg(record.value,selected),size:[36,36],offset:[0,16]},
      properties: record
    };
    if(showLabels || selected){
      entityOptions.label = {
        text: record.name + valueText,
        size: selected ? 15 : 11,
        offset: [0,24,0],
        color: selected ? "rgba(32,65,154,.98)" : "rgba(24,50,56,.94)",
        outlineColor: "rgba(255,255,255,.96)",
        outline: 2
      };
    }
    return new OG.Entity(entityOptions);
  });
  markerLayer.setEntities(entities);
}

function flyToRecord(record){
  if(!OG || !globe || !globe.planet || !globe.planet.camera) return;
  globe.planet.camera.flyLonLat(new OG.LonLat(
    record.longitude,record.latitude,Math.max(800000,center.height/3)
  ),{duration:900});
}

function clearDetails(){
  selectedRecord = null;
  details.classList.remove("visible");
  renderLayer();
}

document.getElementById("closeDetails").addEventListener("click",clearDetails);
document.getElementById("closeDetailControl").addEventListener("click",clearDetails);
document.getElementById("flyTo").addEventListener("click",()=>{if(selectedRecord)flyToRecord(selectedRecord)});
document.getElementById("resetView").addEventListener("click",()=>{
  clearDetails();
  if(OG && globe && globe.planet && globe.planet.camera){
    globe.planet.camera.flyLonLat(
      new OG.LonLat(center.lon,center.lat,center.height),
      {duration:700}
    );
  }
});

function withTimeout(promise, label){
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(
      () => reject(new Error("timed out after " + (LOAD_TIMEOUT_MS/1000) + "s")),
      LOAD_TIMEOUT_MS
    );
    promise.then(
      value => { window.clearTimeout(timer); resolve(value); },
      error => { window.clearTimeout(timer); reject(error); }
    );
  });
}

async function loadOpenGlobus() {
  const failures = [];

  for (const candidate of assetCandidates) {
    try {
      const module = await withTimeout(import(candidate.js), candidate.name);

      // A host can answer with a bundle that lacks the classes we need
      // (wrong version, proxy error page...). Treat that as a failed host.
      const missing = REQUIRED_EXPORTS.filter(key => !module || module[key] === undefined);
      if (missing.length) {
        throw new Error("bundle is missing " + missing.join(", "));
      }

      // CSS is cosmetic; append it only after the matching JS bundle loads so
      // a blocked stylesheet cannot prevent the globe from booting.
      const stylesheet = document.createElement("link");
      stylesheet.rel = "stylesheet";
      stylesheet.href = candidate.css;
      document.head.appendChild(stylesheet);

      return {module, candidate};
    } catch (error) {
      const message = error && error.message ? error.message : String(error);
      failures.push(candidate.name + ": " + message);
    }
  }

  throw new Error(
    "All OpenGlobus asset hosts failed. " + failures.join(" | ")
  );
}

async function boot() {
  try {
    const {module: openGlobus, candidate} = await loadOpenGlobus();
    OG = openGlobus;

    const osm = new OG.OpenStreetMap("OpenStreetMap", {
      isBaseLayer: true,
      visibility: true,
      attribution: "© OpenStreetMap contributors, ODbL"
    });

    globe = new OG.Globe({
      target: "globus",
      name: "EOR Atlas",
      terrain: new OG.GlobusRgbTerrain(),
      layers: [osm],
      // Start with the safest WebGL pipeline. MSAA/atmosphere/deferred
      // rendering add shader programs and are not required for the Earth view.
      atmosphereEnabled: false,
      resourcesSrc: candidate.resources,
      fontsSrc: candidate.fonts,
      msaa: 0,
      deferredDisabled: true,
      idleMode: false,
      navigation: {mode: "north", inertia: .18, zoomSpeed: 1.15}
    });

    const webglCanvas = document.querySelector("#globus canvas");
    if (!webglCanvas) {
      throw new Error("OpenGlobus created no WebGL canvas (is WebGL enabled in this browser?).");
    }
    webglCanvas.addEventListener("webglcontextlost", event => {
      event.preventDefault();
      status.classList.remove("hidden");
      status.innerHTML = "<b>WebGL context was lost.</b><br><span style='font-size:11px'>The browser/GPU reset the 3D renderer. Reload the page to restore it.</span>";
      console.error("OpenGlobus WebGL context lost");
    });
    webglCanvas.addEventListener("webglcontextrestored", () => {
      status.classList.add("hidden");
      console.info("OpenGlobus WebGL context restored");
    });

    markerLayer = new OG.Vector("EOR Atlas Records", {
      entities: [],
      pickingEnabled: true,
      async: true
    });
    markerLayer.addTo(globe.planet);

    if (OG.control && OG.control.KeyboardNavigation) {
      globe.renderer.addControl(new OG.control.KeyboardNavigation());
    }

    globe.renderer.events.on("lclick", event => {
      const picked = event.pickingObject;
      if (!picked || !picked.properties || !picked.properties.name) return;
      renderDetails(picked.properties);
      flyToRecord(picked.properties);
    });

    renderLayer();

    if (markerLayer.getEntities().length !== records.length) {
      throw new Error(
        "EOR Atlas vector layer entity count mismatch: " +
        markerLayer.getEntities().length + " vs " + records.length
      );
    }

    // OpenGlobus 0.28.7 does not activate the renderer by default.
    // Starting it explicitly is required for the planet and vector layer to draw.
    globe.start();

    const resizeRenderer = () => {
      if (globe && globe.renderer && globe.renderer.isInitialized()) {
        globe.renderer.resize();
      }
    };
    window.addEventListener("resize", resizeRenderer);
    window.requestAnimationFrame(() => {
      resizeRenderer();
      globe.planet.camera.flyLonLat(
        new OG.LonLat(center.lon, center.lat, center.height),
        {duration: 700}
      );
      window.requestAnimationFrame(() => status.classList.add("hidden"));
    });
  } catch (error) {
    console.error("OpenGlobus initialization failed:", error);
    status.classList.remove("hidden");
    status.innerHTML =
      "<b>3D Earth could not be initialized</b><br>" +
      "<span style='font-size:11px'>" +
      escapeHtml(error && error.message ? error.message : String(error)) +
      "</span>";
  }
}

boot();
</script>
</body>
</html>"""

    asset_candidates = json.dumps(OPEN_GLOBUS_CANDIDATES, ensure_ascii=False, separators=(",", ":"))

    return (
        template.replace("__ASSET_CANDIDATES__", asset_candidates)
        .replace("__HEIGHT__", str(safe_height))
        .replace("__CENTER_LAT__", str(float(center_lat)))
        .replace("__CENTER_LON__", str(float(center_lon)))
        .replace("__CAMERA_HEIGHT__", str(float(camera_height)))
        .replace("__SHOW_LABELS__", "true" if show_labels else "false")
        .replace("__TITLE__", _safe_text(title, "EOR Atlas Globe"))
        .replace("__SUBTITLE__", _safe_text(subtitle, "Interactive OpenGlobus map"))
        .replace("__PAYLOAD__", payload)
    )


def render_openglobus_map(
    dataframe: pd.DataFrame,
    *,
    latitude: str,
    longitude: str,
    name: str,
    value: str | None = None,
    value_label: str = "Value",
    detail_columns: Sequence[tuple[str, str]] = (),
    title: str = "EOR Atlas Globe",
    subtitle: str = "Interactive 3D EOR portfolio map",
    height: int = 560,
    camera_height: float = 11000000,
    show_labels: bool = True,
) -> None:
    """Render a workbook/dataframe-backed OpenGlobus map inside Streamlit."""
    records = _normalise_records(
        dataframe,
        latitude=latitude,
        longitude=longitude,
        name=name,
        value=value,
        value_label=value_label,
        detail_columns=detail_columns,
    )
    if not records:
        raise ValueError("OpenGlobus map data cannot be empty.")

    center_lat = sum(float(item["latitude"]) for item in records) / len(records)
    center_lon = sum(float(item["longitude"]) for item in records) / len(records)

    components.html(
        _build_openglobus_html(
            records,
            title=title,
            subtitle=subtitle,
            height=height,
            center_lat=center_lat,
            center_lon=center_lon,
            camera_height=camera_height,
            show_labels=show_labels,
        ),
        height=max(520, int(height)),
        scrolling=False,
    )


__all__ = [
    "OPEN_GLOBUS_VERSION",
    "OPEN_GLOBUS_CANDIDATES",
    "render_openglobus_map",
    "_build_openglobus_html",
    "_normalise_records",
]
