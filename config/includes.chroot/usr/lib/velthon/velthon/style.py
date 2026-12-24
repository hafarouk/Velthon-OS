"""Writes the menu bar, Control Center and menu colours for the chosen VELTHON theme."""
import os
import re
import sys

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

t = C.theme()
d = C.CONF_DIR
bar_bg = C.with_alpha(t["bg"], 0.62 if t["dark"] else 0.84)  # the theme's own colour, not one cream for every light theme

waybar = f"""
* {{ font-family: Inter, "Font Awesome", sans-serif; font-size: 13px; min-height: 0; border: none; border-radius: 0; }}
window#waybar {{ background: {bar_bg}; color: {t['text']}; }}
#image.velthon {{ padding: 0 7px; margin: 3px 0 3px 6px; background: #FFFFFF; border: 1px solid alpha(#F8C400, 0.8);
                  border-radius: 9px 0 0 9px; }}
#custom-app {{ font-weight: 400; padding: 0 12px 0 4px; margin: 3px 0; background: alpha({t['accent']}, 0.16);
               border-radius: 0 9px 9px 0; }}
#image.velthon:hover {{ background: #FFF6D6; }}
#custom-app:hover {{ background: alpha({t['accent']}, 0.32); }}
#custom-search, #custom-android, #custom-control, #pulseaudio, #network, #bluetooth, #battery, #clock, #tray {{ padding: 0 9px; color: {t['text']}; }}
#custom-control {{ color: {t['accent']}; }}
#battery.warning {{ color: #E5A50A; }}
#battery.critical {{ color: #E5484D; }}
#battery.charging {{ color: {t['accent']}; }}
#clock {{ padding-right: 14px; font-weight: 400; }}
tooltip {{ background: {t['surface']}; border: 1px solid {t['edge']}; border-radius: 10px; }}
tooltip label {{ color: {t['text']}; }}
"""

swaync = f"""
* {{ font-family: Inter, sans-serif; }}
/* one clean panel; sections divided by thin lines, no boxes */
.control-center {{ background: {C.with_alpha(t['glass'], 0.97)}; border: 1px solid {t['edge']}; border-radius: 16px; color: {t['text']}; margin: 6px; padding: 6px 4px; }}
.control-center .widget-title {{ margin: 6px 14px 2px 14px; }}
.control-center .widget-title > label {{ color: {t['text']}; font-size: 15px; font-weight: 400; }}
.control-center .widget-title > button {{ background: transparent; color: {t['accent']}; border: none; box-shadow: none; font-size: 12px; padding: 2px 6px; }}
.control-center .widget-title > button:hover {{ background: alpha({t['accent']}, 0.12); border-radius: 8px; }}
.widget-dnd {{ margin: 4px 14px 8px 14px; padding-bottom: 10px; border-bottom: 1px solid {t['edge']}; }}
.widget-dnd > label {{ color: {t['text']}; font-size: 13px; }}
.widget-dnd > switch {{ background: alpha({t['muted']}, 0.35); border: none; border-radius: 12px; }}
.widget-dnd > switch:checked {{ background: {t['accent']}; }}
.widget-dnd > switch slider {{ background: #FFFFFF; border-radius: 10px; }}
.widget-buttons-grid {{ margin: 0 10px; padding: 4px 0 10px 0; border-bottom: 1px solid {t['edge']}; background: transparent; }}
.widget-buttons-grid > flowbox > flowboxchild > button {{ background: transparent; color: {t['text']}; border: none; box-shadow: none;
   border-radius: 50%; min-width: 40px; min-height: 40px; font-size: 16px; margin: 2px; }}
.widget-buttons-grid > flowbox > flowboxchild > button:hover {{ background: alpha({t['text']}, 0.08); }}
.widget-buttons-grid > flowbox > flowboxchild > button.toggle:checked {{ background: alpha({t['accent']}, 0.18); color: {t['accent']}; }}
.widget-volume, .widget-backlight {{ background: transparent; margin: 0 14px; padding: 6px 0; }}
.widget-backlight {{ padding-bottom: 10px; border-bottom: 1px solid {t['edge']}; }}
.widget-volume label, .widget-backlight label {{ color: {t['muted']}; font-size: 14px; }}
.widget-mpris {{ background: transparent; margin: 0 14px; padding: 8px 0; border-bottom: 1px solid {t['edge']}; }}
scale trough {{ background: alpha({t['muted']}, 0.30); min-height: 4px; border-radius: 2px; }}
scale trough highlight {{ background: {t['accent']}; border-radius: 2px; }}
scale slider {{ background: #FFFFFF; min-width: 14px; min-height: 14px; border-radius: 7px; box-shadow: 0 1px 3px rgba(0,0,0,0.35); }}
.control-center-list {{ background: transparent; }}
.control-center .notification-row {{ outline: none; }}
.control-center .notification-row .notification-background {{ background: transparent; border: none; box-shadow: none; padding: 0; margin: 0 8px; }}
.control-center .notification-row .notification-background .notification {{ background: transparent; border: none; border-bottom: 1px solid {t['edge']};
   border-radius: 0; box-shadow: none; padding: 8px 6px; color: {t['text']}; }}
.notification .summary {{ color: {t['text']}; font-weight: 400; font-size: 13px; }}
.notification .body {{ color: {t['muted']}; font-size: 12px; }}
.notification .time {{ color: {t['muted']}; font-size: 11px; margin-right: 6px; }}
.notification-row .close-button {{ background: transparent; color: {t['muted']}; border: none; box-shadow: none; }}
/* pop-up notifications: a single clean card */
.floating-notifications .notification-row .notification-background .notification {{ background: {C.with_alpha(t['glass'], 0.97)};
   border: 1px solid {t['edge']}; border-radius: 14px; color: {t['text']}; padding: 10px; }}
progressbar progress {{ background: {t['accent']}; }}
"""

r = t["bg"].lstrip("#")
fuzzel = f"""[main]
font=Inter:size=12
icon-theme={C.gtk_icon_theme(t)}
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
waybar, swaync = C.ink_on_accent(waybar, t), C.ink_on_accent(swaync, t)     # dark text on anything gold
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
@define-color theme_bg_color {t['bg']};
@define-color theme_base_color {t['surface']};
@define-color theme_fg_color {t['text']};
@define-color theme_text_color {t['text']};
@define-color window_bg_color {t['bg']};
@define-color view_bg_color {t['surface']};
@define-color headerbar_bg_color {t['surface']};
@define-color borders {('rgba(255,255,255,0.10)' if dark else 'rgba(0,0,0,0.12)')};
* {{ -gtk-outline-radius: 8px; }}
window, .background {{ background-color: @theme_bg_color; color: @theme_fg_color; }}
headerbar, .titlebar {{ background: {t['bg']}; border: none; border-bottom: 1px solid @borders; box-shadow: none; min-height: 38px; }}
button {{ border-radius: 8px; box-shadow: none; text-shadow: none; -gtk-icon-shadow: none; }}
button:not(.suggested-action):not(.destructive-action) {{ background-image: none; }}
button.flat:hover, toolbar button:hover {{ background: alpha({t['text']}, 0.07); }}
button.suggested-action {{ background: {t['accent']}; color: {t['ink']}; border: none; }}
button.suggested-action:disabled, button.suggested-action:disabled label {{ background: alpha({t['accent']}, 0.35); color: alpha({t['ink']}, 0.75); }}
/* every app's buttons (password window, dialogs, Firefox's file picker…) in the theme: readable, never dimmed */
button:not(.flat):not(.suggested-action):not(.destructive-action):not(.titlebutton) {{ background-color: {t['surface']}; color: {t['text']};
    border: 1px solid {('rgba(255,255,255,0.16)' if dark else 'rgba(0,0,0,0.14)')}; }}
button:not(.flat):not(.suggested-action):not(.destructive-action):not(.titlebutton):hover {{ background-color: alpha({t['accent']}, 0.14); border-color: alpha({t['accent']}, 0.55); }}
button label, button:disabled label {{ color: inherit; }}
button:disabled {{ color: alpha({t['text']}, 0.55); }}
button.default, dialog .dialog-action-area button.default, .dialog-action-box button.default {{ background-color: {t['accent']}; color: {t['ink']}; border-color: {t['accent']}; font-weight: 400; }}
button.default:hover {{ background-color: shade({t['accent']}, 1.08); }}
button.destructive-action {{ background: #E5484D; color: #FFFFFF; border: none; }}
entry {{ border-radius: 9px; background-color: {t['surface']}; color: {t['text']}; caret-color: {t['accent']}; border: 1px solid {t['edge']}; }}
entry text, entry text placeholder {{ color: {t['text']}; }}
entry text placeholder {{ color: {t['muted']}; }}
spinbutton, spinbutton entry, combobox entry, textview, textview text {{ background-color: {t['surface']}; color: {t['text']}; }}
button.suggested-action label, button.suggested-action {{ color: {t['ink']}; }}
entry:focus {{ box-shadow: 0 0 0 3px alpha({t['accent']}, 0.22); border-color: alpha({t['accent']}, 0.70); }}
selection, *:selected, row:selected, treeview.view:selected, iconview:selected {{ background-color: alpha({t['accent']}, 0.85); color: {t['ink']}; }}
switch:checked {{ background: {t['accent']}; border-color: {t['accent']}; }}
scale highlight, progressbar progress, levelbar block.filled {{ background: {t['accent']}; border-color: {t['accent']}; }}
checkbutton check:checked, radiobutton radio:checked {{ background-color: {t['accent']}; color: {t['ink']}; border-color: {t['accent']}; }}
window.popup, window.popup.background, combobox window {{ background-color: {t['surface']}; }}
menu, .menu, .context-menu, combobox window menu, window.popup menu {{ background-color: {t['surface']}; color: {t['text']}; border-radius: 10px; }}
popover.background, popover.background contents {{ background-color: {t['surface']}; color: {t['text']}; border-radius: 10px; }}
menuitem, menuitem label, menu menuitem label, popover label, popover modelbutton {{ color: {t['text']}; }}
menuitem:disabled label {{ color: {t['muted']}; }}
menu arrow, .menu arrow, menu > arrow {{ background-color: {t['surface']}; color: {t['text']}; border: none; min-height: 16px; }}
tooltip label, tooltip * {{ color: #FFFFFF; }}
* {{ font-weight: normal; }}
label, .title, headerbar .title, .heading, button, entry, menuitem, row label, tab label {{ font-weight: normal; }}
menuitem:hover {{ background: alpha({t['accent']}, 0.16); color: {t['text']}; }}
menu, .menu, .context-menu {{ padding: 4px; border: 1px solid @borders; }}
menuitem {{ padding: 5px 10px; border-radius: 6px; }}
tooltip, tooltip.background {{ background: {'#1E1F23' if dark else '#2A2A2A'}; color: #FFFFFF; border-radius: 6px; }}
notebook > header {{ background: {t['bg']}; border-color: @borders; }}
notebook > header tab:checked {{ box-shadow: inset 0 -2px {t['accent']}; }}
scrollbar slider {{ border-radius: 6px; min-width: 6px; min-height: 6px; }}
.view, iconview, treeview.view, textview text, list, .content-view {{ background-color: {t['surface']}; color: {t['text']}; }}
menubar, toolbar, .toolbar, .primary-toolbar {{ background: {t['surface']}; color: {t['text']}; border: none; }}
statusbar {{ background: {t['surface']}; color: {t['muted']}; }}
dialog .dialog-vbox, messagedialog .dialog-vbox {{ background: {t['bg']}; }}
/* laptop pattern: tinted sidebar, clean white (or dark) content */
.sidebar, placessidebar, placessidebar list, .thunar .sidebar {{ background: {t['bg']}; border-right: 1px solid @borders; }}
placessidebar row {{ border-radius: 6px; margin: 1px 6px; min-height: 28px; }}
placessidebar row:selected {{ background: alpha({t['accent']}, 0.18); color: {t['text']}; }}
pathbar button, .path-bar button {{ border-radius: 6px; padding: 2px 8px; }}
"""
ini = f"""[Settings]
gtk-theme-name={'Adwaita-dark' if dark else 'Adwaita'}
gtk-icon-theme-name={C.gtk_icon_theme(t)}
gtk-application-prefer-dark-theme={1 if dark else 0}
gtk-font-name=Noto Sans {round(10 * k)}
gtk-cursor-theme-name={"Adwaita" if C.settings().get("cursor", "velthon") == "standard" else "VELTHON-cursor"}
gtk-decoration-layout={":minimize,maximize,close" if C.settings().get("window_buttons") == "classic" else "close,minimize,maximize:"}
"""
for v in ("gtk-3.0", "gtk-4.0"):
    gd = os.path.join(C.HOME, ".config", v)
    os.makedirs(gd, exist_ok=True)
    with open(os.path.join(gd, "gtk.css"), "w") as f:
        f.write(C.ink_on_accent(gtk, t))
    with open(os.path.join(gd, "settings.ini"), "w") as f:
        f.write(ini)

# window title and menu fonts (labwc)
rc = os.path.join(C.HOME, ".config", "labwc", "rc.xml")
if os.path.exists(rc):
    x = open(rc).read()
    for place, base in (("ActiveWindow", 10), ("InactiveWindow", 10), ("MenuItem", 10), ("OnScreenDisplay", 11)):
        x = re.sub(rf'(<font place="{place}"><name>[^<]*</name><size>)\d+(</size>)', rf"\g<1>{round(base * k)}\g<2>", x)
    # power menu keys (added for people set up before they existed): power key, Ctrl+Alt+Delete, Super+X
    if "velthon-session power" not in x and "<keyboard>" in x:
        keys = "".join(f'\n    <keybind key="{k}"><action name="Execute" command="velthon-session {c}"/></keybind>'
                       for k, c in (("XF86PowerOff", "power-key"), ("C-A-Delete", "power"), ("W-x", "power")))
        x = x.replace("<keyboard>", "<keyboard>" + keys, 1)
    # VELTHON AI keys: Super+J opens it, Super+Shift+J opens it listening
    if "velthon-ai" not in x and "<keyboard>" in x:
        x = x.replace("<keyboard>", '<keyboard>\n    <keybind key="W-j"><action name="Execute" command="velthon-ai"/></keybind>'
                      '\n    <keybind key="W-S-j"><action name="Execute" command="velthon-ai --listen"/></keybind>', 1)
    # small tools: clipboard history (Super+V), screenshot to mark up (Super+Shift+S), Focus (Super+F),
    # send to phone (Super+Shift+Q) — each runs only when pressed
    for k, c in (("W-v", "velthon-clip pick"), ("W-S-s", "velthon-shot"), ("W-f", "velthon-focus 25"), ("W-S-q", "velthon-qr")):
        if f'key="{k}"' not in x and "<keyboard>" in x:
            x = x.replace("<keyboard>", f'<keyboard>\n    <keybind key="{k}"><action name="Execute" command="{c}"/></keybind>', 1)
    # pen top button (Surface Pen and others): click, double-click, hold
    for k, c in (("W-F20", "velthon-session pen-button click"), ("W-F19", "velthon-session pen-button double"),
                 ("W-F18", "velthon-session pen-button hold")):
        if f'key="{k}"' not in x and "<keyboard>" in x:
            x = x.replace("<keyboard>", f'<keyboard>\n    <keybind key="{k}"><action name="Execute" command="{c}"/></keybind>', 1)
    # a key only VELTHON presses: full size off and on, so a window lays itself out again (see refit_maximized)
    if 'key="C-A-W-F12"' not in x and "<keyboard>" in x:
        x = x.replace("<keyboard>", '<keyboard>\n    <keybind key="C-A-W-F12"><action name="ToggleMaximize"/></keybind>', 1)
    # keys only VELTHON presses: tablet look (no title bar, full screen) and PC look (title bar back) for a window
    x = re.sub(r'\s*<keybind key="C-A-W-F(?:7|8|9|10|11)">.*?</keybind>', '', x, flags=re.S)   # always the current ones
    for k, acts in (("C-A-W-F11", '<action name="Maximize"/>'),
                    ("C-A-W-F10", '<action name="SetDecorations" decorations="full"/>'),
                    ("C-A-W-F7", '<action name="HideCursor"/>'),          # tablet mode: no cursor on screen
                    ("C-A-W-F8", '<action name="UnMaximize"/><action name="SnapToEdge" direction="left"/>'),     # split screen: left half
                    ("C-A-W-F9", '<action name="UnMaximize"/><action name="SnapToEdge" direction="right"/>')):   # split screen: right half
        if f'key="{k}"' not in x and "<keyboard>" in x:
            x = x.replace("<keyboard>", f'<keyboard>\n    <keybind key="{k}">{acts}</keybind>', 1)
    # tablet mode: every app opens full screen (a rule VELTHON adds and takes away again)
    # and without title bars, as on an Android tablet (apps are switched and closed in the open-apps view)
    old_rule = '<windowRule identifier="*" type="normal"><action name="Maximize"/></windowRule><!--velthon-tablet-->'
    tab_rule = ('<windowRule identifier="*" type="normal"><action name="Maximize"/>'
                '</windowRule><!--velthon-tablet-->')   # full screen, with its title bar and × to close it
    x = x.replace(old_rule, "").replace(tab_rule, "")
    if C.settings().get("tablet_active") and "<windowRules>" in x:
        x = x.replace("<windowRules>", "<windowRules>\n    " + tab_rule, 1)
    elif C.settings().get("tablet_active") and "</labwc_config>" in x:
        x = x.replace("</labwc_config>", "  <windowRules>\n    " + tab_rule + "\n  </windowRules>\n</labwc_config>", 1)
    # touchscreens: a tap is a click and a drag is a mouse drag, so every button, switch, menu and slider answers a
    # finger the same way it answers the mouse (some apps and controls ignore raw touch)
    # In tablet mode touch goes to apps as touch (no pointer, so no cursor follows your finger); on a PC with a
    # touchscreen a tap acts as a click.
    x = re.sub(r'\s*<touch [^>]*/>', '', x)
    emu = "no" if C.settings().get("tablet_active") else "yes"
    if "</labwc_config>" in x:
        x = x.replace("</labwc_config>", f'  <touch mouseEmulation="{emu}"/>\n</labwc_config>', 1)
    x = x.replace("<weight>bold</weight>", "")          # no bold window titles
    open(rc, "w").write(x)

# menu-bar clock: 12 or 24 hours (Settings › Date & time)
try:
    wb = open("/etc/velthon/waybar/config.jsonc").read()
    if C.settings().get("clock24"):
        wb = wb.replace("{:%a %b %e  %I:%M %p}", "{:%a %b %e  %H:%M}")
    wb = wb.replace("foreground='#F8C400'", f"foreground='{t['accent']}'")  # notification dot in the theme colour
    if C.settings().get("tablet_active"):
        # tablet mode: a keyboard button on the top bar shows and hides the on-screen keyboard; the bar is taller
        wb = wb.replace('"custom/search",', '"custom/keyboard",\n    "custom/search",', 1)
        wb = wb.replace('"height": 28,', '"height": 36,', 1)
        # the top bar is a status bar, as on a tablet: a finger landing anywhere on it (often the start of the swipe
        # down) opens the Control Center, never the item under the finger (it opened notifications on the right).
        # The VELTHON mark (menu) and the keyboard button keep their own action.
        import re as _re
        shade = "python3 /usr/lib/velthon/velthon/shade.py --open"
        for cmd in ("swaync-client -t -sw", "velthon-settings bluetooth", "velthon-settings wifi", "velthon-settings sound",
                    "velthon-settings battery", "velthon-search", "velthon-settings", "velthon-android stop"):
            wb = wb.replace(f'"on-click": "{cmd}"', f'"on-click": "{shade}"')
        wb = _re.sub(r'"on-click-(right|middle)": "[^"]*"', lambda m: f'"on-click-{m.group(1)}": "{shade}"', wb)
        wb = wb.replace('"on-scroll-up"', '"x-scroll-up"').replace('"on-scroll-down"', '"x-scroll-down"')
        wb = wb.rstrip().rstrip("}").rstrip() + (',\n  "custom/keyboard": {"format": "⌨", "tooltip-format": "On-screen keyboard", '
                                                 '"on-click": "velthon-keyboard"}\n}\n')
    # the VELTHON mark is always the official one (black and gold); on dark bars it sits on its own light tile
    open(os.path.join(d, "waybar.jsonc"), "w").write(wb)
except Exception:
    pass

# LibreOffice: its own light/dark setting follows the VELTHON theme, so its dialogs never mix light pages with
# light text (they did on "System", with the dark theme: labels and buttons were unreadable)
try:
    lo = os.path.join(C.HOME, ".config", "libreoffice", "4", "user", "registrymodifications.xcu")
    want = "2" if dark else "1"          # Misc/ApplicationAppearance: 1 light, 2 dark
    item = ('<item oor:path="/org.openoffice.Office.Common/Misc"><prop oor:name="ApplicationAppearance" oor:op="fuse">'
            f'<value>{want}</value></prop></item>')
    if os.path.exists(lo):
        x = open(lo, encoding="utf-8").read()
        if 'oor:name="ApplicationAppearance"' in x:
            x = re.sub(r'(<item oor:path="/org\.openoffice\.Office\.Common/Misc"><prop oor:name="ApplicationAppearance"[^>]*><value>)\d(</value>)',
                       rf"\g<1>{want}\g<2>", x)
        else:
            x = x.replace("</oor:items>", item + "\n</oor:items>")
    else:
        os.makedirs(os.path.dirname(lo), exist_ok=True)
        x = ('<?xml version="1.0" encoding="UTF-8"?>\n<oor:items xmlns:oor="http://openoffice.org/2001/registry" '
             'xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">\n'
             + item + "\n</oor:items>\n")
    open(lo, "w", encoding="utf-8").write(x)
except Exception:
    pass
