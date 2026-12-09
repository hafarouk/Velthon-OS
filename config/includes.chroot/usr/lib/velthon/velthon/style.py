"""Writes the menu bar, Control Center and menu colours for the chosen VELTHON theme."""
import os
import sys

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

t = C.theme()
d = C.CONF_DIR
bar_bg = "rgba(12,12,12,0.55)" if t["dark"] else "rgba(250,246,238,0.70)"

waybar = f"""
* {{ font-family: Inter, "Font Awesome", sans-serif; font-size: 13px; min-height: 0; border: none; border-radius: 0; }}
window#waybar {{ background: {bar_bg}; color: {t['text']}; }}
#image.velthon {{ padding: 0 10px 0 14px; }}
#custom-app {{ font-weight: 700; padding: 0 10px; }}
#custom-search, #custom-android, #custom-control, #pulseaudio, #network, #bluetooth, #battery, #clock, #tray {{ padding: 0 9px; color: {t['text']}; }}
#custom-control {{ color: {t['accent']}; }}
#battery.warning {{ color: #E5A50A; }}
#battery.critical {{ color: #E5484D; }}
#battery.charging {{ color: {t['accent']}; }}
#clock {{ padding-right: 14px; font-weight: 500; }}
tooltip {{ background: {t['surface']}; border: 1px solid {t['edge']}; border-radius: 10px; }}
tooltip label {{ color: {t['text']}; }}
"""

swaync = f"""
* {{ font-family: Inter, sans-serif; }}
.control-center {{ background: {t['glass'].replace('0.62', '0.92')}; border: 1px solid {t['edge']}; border-radius: 22px; color: {t['text']}; margin: 8px; }}
.control-center .widget-title > label {{ color: {t['text']}; font-size: 18px; font-weight: 600; }}
.control-center .widget-title > button, .widget-dnd > switch {{ background: {t['card']}; color: {t['text']}; border-radius: 12px; border: 1px solid {t['edge']}; }}
.widget-dnd > switch:checked {{ background: {t['accent']}; }}
.widget-buttons-grid > flowbox > flowboxchild > button {{ background: {t['card']}; color: {t['text']}; border-radius: 16px; border: 1px solid {t['edge']}; min-height: 52px; font-size: 18px; }}
.widget-buttons-grid > flowbox > flowboxchild > button.toggle:checked {{ background: {t['accent']}; color: {t['ink']}; }}
.widget-volume, .widget-backlight, .widget-mpris {{ background: {t['card']}; border-radius: 16px; padding: 8px 12px; margin: 6px 0; }}
trough highlight {{ background: {t['accent']}; }}
.notification-row .notification-background .notification {{ background: {t['card']}; border: 1px solid {t['edge']}; border-radius: 16px; color: {t['text']}; }}
.notification-row .notification-background .notification .summary {{ color: {t['text']}; font-weight: 600; }}
.notification-row .notification-background .notification .body {{ color: {t['muted']}; }}
.floating-notifications .notification-row .notification-background .notification {{ background: {t['glass'].replace('0.62', '0.94')}; }}
progressbar progress {{ background: {t['accent']}; }}
"""

r = t["bg"].lstrip("#")
fuzzel = f"""[main]
font=Inter:size=12
icon-theme=Papirus
terminal=foot
layer=overlay
horizontal-pad=16
vertical-pad=12
inner-pad=8
[colors]
background={r}f0
text={t['text'].lstrip('#')}ff
match={t['accent'].lstrip('#')}ff
selection={t['accent'].lstrip('#')}ff
selection-text={t['ink'].lstrip('#')}ff
selection-match={t['ink'].lstrip('#')}ff
border={t['accent'].lstrip('#')}66
[border]
width=1
radius=14
"""

os.makedirs(d, exist_ok=True)
for name, text in (("waybar.css", waybar), ("swaync.css", swaync), ("fuzzel.ini", fuzzel)):
    with open(os.path.join(d, name), "w") as f:
        f.write(text)
