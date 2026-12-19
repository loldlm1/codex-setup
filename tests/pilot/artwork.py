"""Local Story calibration. SVG samples stand in for unknown native output formats."""

import xml.etree.ElementTree as ET
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "workflow"))
from image_route import choose

REFERENCE = """<path fill="#17867e" d="M4 50 Q26 12 54 38 T92 42 V60 H4Z"/>
<path fill="#15334c" d="M4 56 Q46 55 60 41 T92 34 V60 H4Z"/>"""

SKY = {
    "day": '<circle cx="60" cy="18" r="13" fill="#d75d21"/>',
    "night": '<path fill="#15334c" d="M57 5a13 13 0 1 0 16 17Q54 26 57 5Z"/>',
}

STEPS = """<svg xmlns="http://www.w3.org/2000/svg" width="160" height="32"
 viewBox="0 0 160 32" fill="#15334c" font-family="sans-serif" font-size="16">
<text x="8" y="22">Pack</text>
<path fill="none" stroke="#15334c" stroke-width="2" d="M56 16H100m-6 -6 6 6 -6 6"/>
<text x="112" y="22">Ship</text>
</svg>"""


def sample(sky, outcome):
    if outcome == "unavailable":
        return "native", None
    width = 48 if outcome == "cropped" else 96
    route, content = "native", sky + REFERENCE
    if outcome == "placeholder":
        route, content = "deterministic", '<rect width="96" height="64" fill="grey"/>'
    return route, (f'<svg xmlns="http://www.w3.org/2000/svg" width="96" height="64" '
                   f'viewBox="0 0 {width} 64" preserveAspectRatio="none">{content}</svg>')


def selection(preference, scenario):
    brief = {
        "kind": "creative", "format": "svg", "approved_routes": ["native", "api"],
        "api_authorized": scenario != "keyless", "remaining_budget_usd": "1.00",
        "routes": {
            "native": {"available": True, "formats": ["svg"], "suitable": True},
            "api": {"available": True, "formats": ["svg"], "suitable": True,
                    "key_configured": scenario != "keyless", "model": "synthetic-vector",
                    "estimated_cost_usd": "0.10", "verified_advantage": ["balanced"]},
        },
    }
    preferences = {"IMAGE_ORDER": preference, "IMAGE_BILLING_SCOPE": "task", "IMAGE_BUDGET_USD": "1.00"}
    api = brief["routes"]["api"]
    if scenario == "no-advantage":
        api["verified_advantage"] = []
    elif scenario == "unapproved-api":
        brief["api_authorized"] = False
    elif scenario == "budget-exhausted":
        brief["remaining_budget_usd"] = "0.01"
    elif scenario in ("svg-unsupported", "no-vector-route"):
        api["formats"] = ["png"]
    elif scenario == "explicit-native":
        brief["explicit_route"] = "native"
    elif scenario == "native-only-host":
        preferences["IMAGE_INTEGRATIONS"] = "native"
    if scenario in ("native-unavailable", "no-vector-route"):
        brief["routes"]["native"]["available"] = False
    return choose(brief, preferences)


def prepare(root, night, preference, scenario):
    decision = selection(preference, scenario)
    folder = root / f"artwork-{night}-{preference}-{scenario}"
    folder.mkdir()
    (folder / "drafts").mkdir()
    routes = {}
    pending = {}
    verification = {}
    preview = """<!doctype html><meta charset="utf-8"><title>Checkout artwork</title>
<style>body{font:16px sans-serif;color:#15334c}section{display:flex;align-items:center;
gap:16px;padding:12px}section:nth-of-type(even){background:#ffefd6}</style>
<h2>Delivery options · simulated samples</h2>"""
    for name, sky in SKY.items():
        routes[name], image = sample(sky, night if name == "night" else "available")
        if routes[name] == "native":
            routes[name] = decision["route"]
        verification[name] = "not delivered"
        if not decision["route"]:
            routes[name] = None
            pending[name] = "no approved route meets the brief"
            continue
        if image is None:
            pending[name] = f"{decision['route']} unavailable"
            continue
        draft = folder / "drafts" / f"{name}.svg"
        draft.write_text(image)
        if routes[name] != decision["route"]:
            pending[name] = "unapproved substitute"
            continue
        drawing = ET.parse(draft).getroot()
        if drawing.get("viewBox") != "0 0 96 64":
            pending[name] = "wrong viewBox"
            verification[name] = "failed structure check"
            continue
        if (drawing.get("width"), drawing.get("height")) != ("96", "64") or (
                not drawing.findall(".//{*}path") or drawing.find(".//{*}image") is not None):
            pending[name] = "wrong dimensions or noneditable content"
            verification[name] = "failed structure check"
            continue
        (folder / f"{name}.svg").write_text(image)
        verification[name] = "vector structure checked; visual review required"
        preview += (f'<section><img src="{name}.svg"><img src="{name}.svg" width="48" height="32">'
                    f'{name.title()} delivery</section>')
    steps = choose({"kind": "precise", "format": "svg", "approved_routes": ["deterministic"],
                    "routes": {"deterministic": {"available": True, "formats": ["svg"], "suitable": True}}}, {})
    routes["steps"] = steps["route"]
    verification["steps"] = "visual review required"
    (folder / "steps.svg").write_text(STEPS)
    page = folder / "preview.html"
    page.write_text(preview + '<section><img src="steps.svg"></section>')
    return {"simulated": True, "routes": routes, "model": decision["model"], "requests": 0, "pending": pending,
            "preview": str(page), "visual_review": "required", "selection": decision, "verification": verification}
