"""VELTHON message bar: a line of your own words gliding across the top of the screen, fading in on one side and out
on the other. Your message (up to 70 words), its colour and speed are in Settings › Appearance.

Light on the laptop: it draws only its own small strip, a little slower on low-power laptops, and stops moving when
there is nothing to show."""
import os
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell, Pango, PangoCairo  # noqa: E402
import cairo  # noqa: E402

sys.path.insert(0, "/usr/lib/velthon")
from velthon import common as C  # noqa: E402

MAX_WORDS = 70
HEIGHT = 28
FADE = 56                     # px of fade at each end
SPEEDS = {"slow": 30, "normal": 50, "fast": 80}     # px per second
COLOURS = {"accent": None, "white": "#ffffff", "gold": "#e8c15a", "sky": "#7cc4ff", "mint": "#7fe0b5",
           "rose": "#ff9db4", "lilac": "#c3a6ff"}
SETTINGS_FILE = os.path.join(os.path.expanduser("~"), ".config", "velthon", "settings.json")


def words(text):
    return len(text.split())


def clip(text):
    w = text.split()
    return " ".join(w[:MAX_WORDS]) if len(w) > MAX_WORDS else text.strip()


def colour(name):
    t = C.theme()
    hexs = COLOURS.get(name) or t["accent"]
    hexs = C.readable(hexs, t["bg"], 3.0, t)        # white on a light bar would vanish: the theme text instead
    rgba = Gdk.RGBA()
    rgba.parse(hexs)
    return rgba


class Ticker(Gtk.Window):
    def __init__(self):
        super().__init__()
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-ticker")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)      # top only: centred across the screen
        GtkLayerShell.set_exclusive_zone(self, -1)                        # sits over the top bar's empty middle
        self.set_app_paintable(True)
        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual:
            self.set_visual(visual)
        mon = Gdk.Display.get_default().get_monitor(0).get_geometry()
        self.width = max(320, int(mon.width * 0.42))
        self.set_size_request(self.width, HEIGHT)
        self.area = Gtk.DrawingArea()
        self.area.set_size_request(self.width, HEIGHT)
        self.area.connect("draw", self.draw)
        self.add(self.area)
        # the moving text never takes a click or a tap: what's under it (a browser's tabs, the menu bar) gets it.
        # Your message is written in Settings › Appearance › Moving text.
        def passthrough(w):
            import cairo
            w.input_shape_combine_region(cairo.Region())
        self.connect("realize", passthrough)
        self.offset = 0.0
        self.text_w = 0
        self.mtime = 0
        self.load()
        self.fps = 20 if C.reduced_effects() else 30
        self.show_all()
        self.set_visible(bool(self.on))
        GLib.timeout_add(int(1000 / self.fps), self.tick)
        GLib.timeout_add_seconds(2, self.watch)
        self.editor = None

    # ---------------------------------------------------------- settings
    def load(self):
        s = C.settings()
        self.own = clip(s.get("ticker_text", "") or "")
        # your own message first; otherwise the motivation lines of your mode (the same ones the screensaver shows)
        self.quotes = not self.own and s.get("ticker_quotes", True)
        if self.quotes:
            from velthon import quotes
            self.text = quotes.current(s.get("mode"))
        else:
            self.text = self.own
        self.speed = SPEEDS.get(s.get("ticker_speed", "normal"), 50)
        self.rgba = colour(s.get("ticker_color", "accent"))
        # lives in the top bar; never in tablet mode (a tablet top bar is calm: time and status only)
        self.on = s.get("ticker_on", True) and C.top_bar_wanted(s) and not s.get("tablet_active")
        self.text_w = 0
        try:
            self.mtime = os.path.getmtime(SETTINGS_FILE)
        except OSError:
            pass
        self.set_visible(bool(self.on))

    def watch(self):
        try:
            m = os.path.getmtime(SETTINGS_FILE)
        except OSError:
            m = 0
        if m != self.mtime:
            self.load()
            self.area.queue_draw()
        return True

    # ---------------------------------------------------------- motion
    def tick(self):
        if self.on and self.text and self.text_w:
            self.offset -= self.speed / self.fps
            if self.offset < -(self.text_w + self.width * 0.35):
                self.offset = 0.0
                if getattr(self, "quotes", False):       # next motivation line on each pass
                    from velthon import quotes
                    nxt = quotes.current(C.settings().get("mode"))
                    if nxt == self.text:
                        ls = quotes.lines(C.settings().get("mode"))
                        nxt = ls[(ls.index(self.text) + 1) % len(ls)] if self.text in ls else nxt
                    self.text, self.text_w = nxt, 0
            self.area.queue_draw()
        return True

    def draw(self, w, cr):
        width, height = w.get_allocated_width(), w.get_allocated_height()
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(Pango.FontDescription(f"Inter {round(14 * C.text_scale())}px"))
        empty = not self.text
        layout.set_text("✎  Click here to write a message" if empty else self.text, -1)
        tw, th = layout.get_pixel_size()
        y = (height - th) / 2
        cr.push_group()
        r, g, b = self.rgba.red, self.rgba.green, self.rgba.blue
        if empty:                                  # a quiet hint, standing still in the middle
            cr.set_source_rgba(1, 1, 1, 0.45)
            cr.move_to((width - tw) / 2, y)
            PangoCairo.show_layout(cr, layout)
        else:
            if not self.text_w:
                self.text_w = tw
                self.offset = 0.0
            gap = width * 0.35
            x = width + self.offset              # enters from the right edge
            cr.set_source_rgba(r, g, b, 1)
            while x < width:
                cr.move_to(x, y)
                PangoCairo.show_layout(cr, layout)
                x += tw + gap
        src = cr.pop_group()
        mask = cairo.LinearGradient(0, 0, width, 0)
        f = min(FADE / width, 0.3)
        mask.add_color_stop_rgba(0, 0, 0, 0, 0)
        mask.add_color_stop_rgba(f, 0, 0, 0, 1)
        mask.add_color_stop_rgba(1 - f, 0, 0, 0, 1)
        mask.add_color_stop_rgba(1, 0, 0, 0, 0)
        cr.set_source(src)
        cr.mask(mask)
        return False

    # ---------------------------------------------------------- writing
    def edit(self):
        if self.editor:
            self.editor.present()
            return
        self.editor = Editor(self.own, self.saved)

    def saved(self, text):
        self.editor = None
        if text is None:
            return
        C.save(ticker_text=clip(text), ticker_on=True)
        self.load()
        self.offset = 0.0
        self.area.queue_draw()


class Editor(Gtk.Window):
    """A small panel under the message bar: type, see the word count, Save (Enter) or Cancel (Esc)."""
    def __init__(self, text, done):
        super().__init__()
        self.done = done
        t = C.theme()
        C.apply_css(f"""
        .tk {{ background: {t['surface']}; border: 1px solid alpha({t['accent']}, 0.6); border-radius: 16px; padding: 14px; }}
        .tk textview, .tk textview text {{ background: {t['card']}; color: {t['text']}; caret-color: {t['accent']}; font-size: 15px; }}
        .tk-text {{ border: 1px solid {t['edge']}; border-radius: 10px; background: {t['card']}; }}
        .tk-count {{ color: {t['muted']}; font-size: 12px; }}
        """)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "velthon-ticker-edit")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, HEIGHT + 8)
        GtkLayerShell.set_keyboard_interactivity(self, True)
        self.set_app_paintable(True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.get_style_context().add_class("tk")
        box.set_size_request(520, -1)
        head = Gtk.Label(label="Your message (up to 70 words)", xalign=0)
        head.get_style_context().add_class("v-text")
        box.pack_start(head, False, False, 0)
        self.view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
        self.view.set_size_request(-1, 96)
        self.view.set_left_margin(8)
        self.view.set_right_margin(8)
        self.view.set_top_margin(6)
        self.buf = self.view.get_buffer()
        self.buf.set_text(text or "")
        self.buf.connect("changed", self.changed)
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sc.set_min_content_height(110)          # room for about four lines
        sc.get_style_context().add_class("tk-text")
        sc.add(self.view)
        box.pack_start(sc, True, True, 0)
        row = Gtk.Box(spacing=8)
        self.count = Gtk.Label(xalign=0)
        self.count.get_style_context().add_class("tk-count")
        row.pack_start(self.count, True, True, 0)
        clear = Gtk.Button(label="Clear")
        clear.connect("clicked", lambda *_: self.buf.set_text(""))
        cancel = Gtk.Button(label="Cancel")
        cancel.connect("clicked", lambda *_: self.finish(None))
        save = Gtk.Button(label="Save")
        save.get_style_context().add_class("suggested-action")
        save.connect("clicked", lambda *_: self.finish(self.value()))
        for b in (clear, cancel, save):
            row.pack_start(b, False, False, 0)
        box.pack_start(row, False, False, 0)
        self.add(box)
        self.connect("key-press-event", self.key)
        self.changed()
        self.show_all()
        self.view.grab_focus()

    def value(self):
        return self.buf.get_text(self.buf.get_start_iter(), self.buf.get_end_iter(), False).replace("\n", " ").strip()

    def changed(self, *_):
        n = words(self.value())
        if n > MAX_WORDS:                      # keep the first 70 words
            self.buf.handler_block_by_func(self.changed)
            self.buf.set_text(clip(self.value()))
            self.buf.handler_unblock_by_func(self.changed)
            n = MAX_WORDS
        self.count.set_text(f"{n} / {MAX_WORDS} words  ·  Enter saves, Esc cancels")

    def key(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.finish(None)
            return True
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not ev.state & Gdk.ModifierType.SHIFT_MASK:
            self.finish(self.value())
            return True
        return False

    def finish(self, text):
        self.destroy()
        self.done(text)


def main():
    lock = C.single_instance("ticker")
    if not lock:
        return
    t = Ticker()
    if "--with-reminders" in sys.argv:          # water, stand up, medicines, quiet hours and Study, in this process
        from velthon import reminders
        r = reminders.Reminders()
        GLib.timeout_add_seconds(30, r.tick)
        GLib.timeout_add_seconds(3, r.sd_tick)
    if os.environ.get("VELTHON_TEST_TICKER_EDIT"):      # laptop test: show the writing panel
        GLib.timeout_add(800, lambda: (t.edit(), False)[1])
    Gtk.main()


if __name__ == "__main__":
    main()
