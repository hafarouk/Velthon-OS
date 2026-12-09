"""Writes the menu bar, Control Center and menu colours for the chosen VELTHON theme."""
import os
import re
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

k = C.text_scale()
waybar, swaync = C.scale_fonts(waybar, k), C.scale_fonts(swaync, k)
fuzzel = re.sub(r"size=(\d+)", lambda m: f"size={round(int(m.group(1)) * k)}", fuzzel)
os.makedirs(d, exist_ok=True)
for name, text in (("waybar.css", waybar), ("swaync.css", swaync), ("fuzzel.ini", fuzzel)):
    with open(os.path.join(d, name), "w") as f:
        f.write(text)

dark = t["dark"]
gtk = f"""/* VELTHON style for apps — written by VELTHON Settings */
@define-color accent_color {t['accent']};
@define-color accent_bg_color {t['accent']};
@define-color accent_fg_color {t['ink']};
@define-color theme_selected_bg_color {t['accent']};
@define-color theme_selected_fg_color {t['ink']};
@define-color theme_bg_color {t['bg'] if dark else '#F2EDE2'};
@define-color theme_base_color {t['surface']};
@define-color theme_fg_color {t['text']};
@define-color theme_text_color {t['text']};
@define-color window_bg_color {t['bg'] if dark else '#F2EDE2'};
@define-color view_bg_color {t['surface']};
@define-color headerbar_bg_color {t['surface']};
@define-color borders {('rgba(255,255,255,0.10)' if dark else 'rgba(0,0,0,0.12)')};
* {{ -gtk-outline-radius: 8px; }}
window, .background {{ background-color: @theme_bg_color; color: @theme_fg_color; }}
headerbar, .titlebar {{ background: {t['surface']}; border: none; box-shadow: none; min-height: 40px; }}
button {{ border-radius: 9px; }}
button.suggested-action {{ background: {t['accent']}; color: {t['ink']}; border: none; }}
entry {{ border-radius: 9px; }}
entry:focus {{ box-shadow: inset 0 0 0 1px {t['accent']}; border-color: {t['accent']}; }}
selection, *:selected, row:selected, treeview.view:selected, iconview:selected {{ background-color: alpha({t['accent']}, 0.85); color: {t['ink']}; }}
switch:checked {{ background: {t['accent']}; border-color: {t['accent']}; }}
scale highlight, progressbar progress, levelbar block.filled {{ background: {t['accent']}; border-color: {t['accent']}; }}
checkbutton check:checked, radiobutton radio:checked {{ background-color: {t['accent']}; color: {t['ink']}; border-color: {t['accent']}; }}
menu, .menu, .context-menu, popover.background contents {{ border-radius: 10px; }}
menuitem:hover {{ background: {t['accent']}; color: {t['ink']}; }}
scrollbar slider {{ border-radius: 6px; min-width: 6px; min-height: 6px; }}
.view, iconview, treeview.view, textview text, list, .content-view {{ background-color: {t['surface']}; color: {t['text']}; }}
menubar, toolbar, .toolbar, .primary-toolbar {{ background: {t['surface']}; color: {t['text']}; border: none; }}
statusbar {{ background: {t['surface']}; color: {t['muted']}; }}
dialog .dialog-vbox, messagedialog .dialog-vbox {{ background: {t['bg'] if dark else '#F2EDE2'}; }}
.sidebar, placessidebar {{ background: {t['surface']}; }}
"""
ini = f"""[Settings]
gtk-theme-name={'Adwaita-dark' if dark else 'Adwaita'}
gtk-icon-theme-name={'Papirus-Dark' if dark else 'Papirus-Light'}
gtk-application-prefer-dark-theme={1 if dark else 0}
gtk-font-name=Inter {round(10 * k)}
gtk-cursor-theme-name=Adwaita
gtk-decoration-layout=close,minimize,maximize:
"""
for v in ("gtk-3.0", "gtk-4.0"):
    gd = os.path.join(C.HOME, ".config", v)
    os.makedirs(gd, exist_ok=True)
    with open(os.path.join(gd, "gtk.css"), "w") as f:
        f.write(gtk)
    with open(os.path.join(gd, "settings.ini"), "w") as f:
        f.write(ini)

# window title and menu fonts (labwc)
rc = os.path.join(C.HOME, ".config", "labwc", "rc.xml")
if os.path.exists(rc):
    x = open(rc).read()
    for place, base in (("ActiveWindow", 10), ("InactiveWindow", 10), ("MenuItem", 10), ("OnScreenDisplay", 11)):
        x = re.sub(rf'(<font place="{place}"><name>[^<]*</name><size>)\d+(</size>)', rf"\g<1>{round(base * k)}\g<2>", x)
    open(rc, "w").write(x)

# menu-bar clock: 12 or 24 hours (Settings › Date & time)
try:
    wb = open("/etc/velthon/waybar/config.jsonc").read()
    if C.settings().get("clock24"):
        wb = wb.replace("{:%a %b %-d  %-I:%M %p}", "{:%a %b %-d  %H:%M}")
    open(os.path.join(d, "waybar.jsonc"), "w").write(wb)
except Exception:
    pass
