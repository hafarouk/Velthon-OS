"""VELTHON screen scale: every screen gets a comfortable size by itself.

A 12" 2160×1440 Surface Pro 3 has 216 pixels per inch: at 100% everything is tiny. VELTHON measures each screen
(pixels and its physical size) and sets the scale Windows would pick for it (100%, 125%, 150%, 175% or 200%).
Settings › Display › Screen size overrides it with a slider (100–250%); "auto" goes back to the measured one.

python3 display.py --apply      at sign-in and when screens change
python3 display.py --auto       print the measured scale for each screen
© 2026 VELTHON.
"""
import json
import math
import subprocess
import sys

import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402


def outputs():
    try:
        return json.loads(subprocess.run(["wlr-randr", "--json"], capture_output=True, text=True, timeout=5).stdout)
    except Exception:
        return []


def measured(o):
    """The scale for this screen from its pixel density (pixels per inch along the diagonal)."""
    mode = next((m for m in o.get("modes", []) if m.get("current")), None)
    phys = o.get("physical_size") or {}
    if not mode or not phys.get("width") or not phys.get("height"):
        return 1.0
    px = math.hypot(mode["width"], mode["height"])
    inch = math.hypot(phys["width"], phys["height"]) / 25.4
    if inch < 7 or inch > 90:                      # TVs and missing sizes: leave at 100%
        return 1.0
    ppi = px / inch
    if ppi < 125:
        return 1.0
    if ppi < 150:
        return 1.25
    if ppi < 185:
        return 1.5
    if ppi < 215:
        return 1.75
    return 2.0 if mode["height"] >= 1800 else 1.5   # 216 ppi at 1440 lines (Surface Pro 3): 150%, as Windows does


def apply():
    want = C.settings().get("display_scale", "auto")
    for o in outputs():
        if not o.get("enabled", True):
            continue
        k = measured(o) if want in (None, "auto") else float(want)
        k = max(1.0, min(2.5, k))
        if abs(float(o.get("scale", 1.0)) - k) > 0.01:
            subprocess.run(["wlr-randr", "--output", o["name"], "--scale", f"{k:g}"], capture_output=True, timeout=5)


if __name__ == "__main__":
    if "--auto" in sys.argv:
        for o in outputs():
            print(o.get("name"), measured(o))
    else:
        apply()
