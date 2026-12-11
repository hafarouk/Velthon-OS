"""Hover names for the Dock and taskbar.

GTK's own tooltips misbehave on layer-shell windows (they came up as an empty white box next to the Dock), so the
name of the icon under the pointer is shown in VELTHON's own small dark pill, placed just outside the bar."""
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell  # noqa: E402

_win = None
_label = None
_timer = None
E = GtkLayerShell.Edge


def _ensure():
    global _win, _label
    if _win:
        return
    _win = Gtk.Window()
    GtkLayerShell.init_for_window(_win)
    GtkLayerShell.set_namespace(_win, "velthon-hint")
    GtkLayerShell.set_layer(_win, GtkLayerShell.Layer.OVERLAY)
    GtkLayerShell.set_keyboard_mode(_win, GtkLayerShell.KeyboardMode.NONE)
    _win.set_app_paintable(True)
    vis = _win.get_screen().get_rgba_visual()
    if vis:
        _win.set_visual(vis)
    _label = Gtk.Label()
    css = Gtk.CssProvider()
    css.load_from_data(b"window { background: transparent; } .v-hint { background: rgba(20,20,24,0.94); color: #F4EFE2;"
                       b" border: 1px solid rgba(242,182,64,0.55); border-radius: 10px; padding: 5px 12px; font-size: 13px; font-weight: 600; }")
    _label.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
    _win.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
    _label.get_style_context().add_class("v-hint")
    _win.add(_label)
    _win.connect("draw", _clear)


def _clear(w, cr):
    import cairo
    cr.set_operator(cairo.OPERATOR_SOURCE)
    cr.set_source_rgba(0, 0, 0, 0)
    cr.paint()
    cr.set_operator(cairo.OPERATOR_OVER)
    return False


def show(widget, text):
    """Show `text` next to `widget` (an icon in a layer-shell bar)."""
    global _timer
    hide()
    if not text:
        return
    _timer = GLib.timeout_add(350, _place, widget, text)


def _place(widget, text):
    global _timer
    _timer = None
    top = widget.get_toplevel()
    if not top or not widget.get_mapped():
        return False
    try:
        mon = Gdk.Display.get_default().get_monitor_at_window(top.get_window()).get_geometry()
    except Exception:
        return False
    tw, th = top.get_allocated_width(), top.get_allocated_height()
    x, y = widget.translate_coordinates(top, 0, 0) or (0, 0)
    a = widget.get_allocation()
    left, right = GtkLayerShell.get_anchor(top, E.LEFT), GtkLayerShell.get_anchor(top, E.RIGHT)
    topa, bottom = GtkLayerShell.get_anchor(top, E.TOP), GtkLayerShell.get_anchor(top, E.BOTTOM)
    ox = GtkLayerShell.get_margin(top, E.LEFT) if left and not right else \
        mon.width - tw - GtkLayerShell.get_margin(top, E.RIGHT) if right and not left else \
        0 if left and right else (mon.width - tw) // 2
    oy = GtkLayerShell.get_margin(top, E.TOP) if topa and not bottom else \
        mon.height - th - GtkLayerShell.get_margin(top, E.BOTTOM) if bottom and not topa else \
        0 if topa and bottom else (mon.height - th) // 2
    _ensure()
    _label.set_text(text)
    _win.show_all()
    lw, lh = _label.get_preferred_width()[1] + 2, _label.get_preferred_height()[1] + 2
    for e in (E.LEFT, E.TOP, E.RIGHT, E.BOTTOM):
        GtkLayerShell.set_anchor(_win, e, e in (E.LEFT, E.TOP))
    side_bar = left and not right and th > tw       # the Side Dock: the name goes to its right
    if side_bar:
        mx, my = ox + tw + 8, oy + y + a.height // 2 - lh // 2
    elif bottom and not topa:
        mx, my = ox + x + a.width // 2 - lw // 2, oy - lh - 6
    else:
        mx, my = ox + x + a.width // 2 - lw // 2, oy + th + 6
    GtkLayerShell.set_margin(_win, E.LEFT, max(4, min(mon.width - lw - 4, mx)))
    GtkLayerShell.set_margin(_win, E.TOP, max(4, my))
    return False


def hide(*_):
    global _timer
    if _timer:
        GLib.source_remove(_timer)
        _timer = None
    if _win:
        _win.hide()


def attach(widget, text_or_fn):
    """Use instead of set_tooltip_text on a bar's buttons."""
    widget.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
    widget.connect("enter-notify-event", lambda w, e: show(w, text_or_fn() if callable(text_or_fn) else text_or_fn))
    widget.connect("leave-notify-event", hide)
    widget.connect("button-press-event", hide)
    widget.connect("unmap", hide)
