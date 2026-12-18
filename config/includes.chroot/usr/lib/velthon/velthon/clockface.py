"""The VELTHON clock, exactly as on the VELTHON launcher's lock screen: Sofia Sans Extra Condensed (SIL OFL, the
launcher's own clock_sofia.ttf), digits set a little tighter than the font's spacing, solid white, cut straight
at 78% of their height, and a gold line laid on the cut. On the laptop the time sits on the left and the line runs
on to the right edge of the space it is given."""
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Pango, PangoCairo  # noqa: E402

FAMILY = "Sofia Sans Extra Condensed"
TRACK = -0.07      # the launcher's GlassClock.TRACK: digits a little closer than the font's own spacing
CUT = 0.78         # the launcher cuts the digits here and lays the gold line on the cut
GOLD = (0xF2 / 255, 0xB6 / 255, 0x40 / 255)    # the launcher's line colour (0xFFF2B640)
GOLD_ON_LIGHT = (0x8A / 255, 0x52 / 255, 0x12 / 255)


class Clock(Gtk.DrawingArea):
    def __init__(self, digit_px, ink=(1, 1, 1), accent=GOLD, shadow=True, line_to_edge=True, look="line"):
        super().__init__()
        # look "line": the lock screen's clock, cut straight with the gold line on the cut.
        # look "glass": the launcher's home-screen clock (GlassClock): whole digits of soft frosted white that
        # melt away toward the bottom, like mist, with no line.
        self.look = look
        self.px, self.ink, self.accent, self.shadow, self.to_edge = digit_px, ink, accent, shadow, line_to_edge
        self.text = ""
        self.suffix = ""        # AM / PM: thin, beside the last digit
        self.text_w = 0
        self.line_w = None      # the line spans the text under it (set_line_width), as asked
        self.line = max(5, round(digit_px / 34))
        self._k = None
        self.connect("draw", self.on_draw)

    def _layout(self, ctx_or_widget, text, size):
        lay = PangoCairo.create_layout(ctx_or_widget) if not isinstance(ctx_or_widget, Gtk.Widget) else ctx_or_widget.create_pango_layout("")
        fd = Pango.FontDescription()
        fd.set_family(FAMILY)
        fd.set_weight(Pango.Weight.NORMAL)      # no bold anywhere (the owner's wish)
        fd.set_absolute_size(size * Pango.SCALE)
        lay.set_font_description(fd)
        attrs = Pango.AttrList()
        attrs.insert(Pango.attr_letter_spacing_new(int(TRACK * size * Pango.SCALE)))
        lay.set_attributes(attrs)
        lay.set_text(text, -1)
        return lay

    def _size(self):
        """Font size that makes a digit exactly px tall, and the digit top inside the layout."""
        if self._k is None:
            ink, _ = self._layout(self, "0", 1000).get_pixel_extents()
            self._k = (1000 * self.px / max(1, ink.height), ink.y * self.px / max(1, ink.height))
        return self._k

    def set_px(self, px):
        """Resize the digits (the desktop shrinks the clock when folders need the room)."""
        px = int(px)
        if px == self.px:
            return
        self.px, self.line, self._k = px, max(5, round(px / 34)), None
        t, self.text = self.text, None
        self.set_text(t or "")

    def cut_y(self):
        return round(self.px * CUT) if self.look == "line" else self.px

    def set_text(self, text, suffix=None):
        if suffix is not None and suffix != self.suffix:
            self.suffix = suffix
            self.text = None
        if text == self.text:
            return
        self.text = text
        size, _ = self._size()
        ink, _ = self._layout(self, text, size).get_pixel_extents()
        self.text_w = ink.width
        if self.suffix:
            sl = self._suffix_layout(self)
            self.text_w += self.gap() + sl.get_pixel_extents()[0].width
        self._resize()

    def gap(self):
        return max(6, round(self.px * 0.07))

    def _suffix_layout(self, ctx_or_widget):
        """AM / PM: a thin weight, about a third of the digits' height."""
        lay = PangoCairo.create_layout(ctx_or_widget) if not isinstance(ctx_or_widget, Gtk.Widget) else ctx_or_widget.create_pango_layout("")
        fd = Pango.FontDescription()
        fd.set_family("Inter")
        fd.set_weight(Pango.Weight.THIN if self.px >= 140 else Pango.Weight.LIGHT)
        fd.set_absolute_size(max(16, self.px * 0.30) * Pango.SCALE)
        lay.set_font_description(fd)
        lay.set_text(self.suffix, -1)
        return lay

    def _draw_suffix(self, cr, digits_ink, x, y_digit_top):
        if not self.suffix:
            return 0
        lay = self._suffix_layout(cr)
        ink, _ = lay.get_pixel_extents()
        sx = x + digits_ink.x + digits_ink.width + self.gap() - ink.x
        if self.look == "line":
            # standing on the gold line, like the digits: its foot just above the line
            sy = self.cut_y() - 1 - max(4, round(self.line * 0.8)) - ink.height - ink.y
        else:
            sy = y_digit_top + self.px * 0.04 - ink.y        # the frosted clock: top-aligned with the digits
        if self.shadow:
            cr.set_source_rgba(0, 0, 0, 0.22)
            cr.move_to(sx + 1, sy + 2)
            PangoCairo.show_layout(cr, lay)
        # the digits' own colour (it already follows the wallpaper: light on dark pictures, dark on light ones)
        cr.set_source_rgba(*self.ink, 0.88)
        cr.move_to(sx, sy)
        PangoCairo.show_layout(cr, lay)
        return sx + ink.x + ink.width

    def set_line_width(self, w):
        """Make the gold line exactly as wide as the text under the clock."""
        w = int(w) if w and w > 20 else None
        if w != self.line_w:
            self.line_w = w
            self._resize()

    def _resize(self):
        wide = max(self.text_w, self.line_w or 0) + 4
        self.set_size_request(-1 if (self.to_edge and not self.line_w) else wide,
                              self.cut_y() + (self.line + 2 if self.look == "line" else 4))
        self.queue_draw()

    def on_draw(self, w, cr):
        if not self.text:
            return False
        a = w.get_allocation()
        size, top = self._size()
        lay = self._layout(cr, self.text, size)
        ink, _ = lay.get_pixel_extents()
        x, y = -ink.x + 1, -top
        cut = self.cut_y()
        if self.look == "glass":
            import cairo
            # the launcher's GlassClock: white 82% at the top, fading out by 84% of the digit height
            cr.push_group()
            cr.set_source_rgba(*self.ink, 0.82)
            cr.move_to(x, y)
            PangoCairo.show_layout(cr, lay)
            pat = cr.pop_group()
            fade = cairo.LinearGradient(0, 0, 0, self.px)
            for stop, a_ in ((0, 1.0), (0.3, 0.90), (0.6, 0.35), (0.84, 0.0), (1, 0.0)):
                fade.add_color_stop_rgba(stop, 0, 0, 0, a_)
            cr.set_source(pat)
            cr.mask(fade)
            self._draw_suffix(cr, ink, x, 0)
            return False
        cr.save()
        cr.rectangle(0, 0, a.width, cut)      # the digits end straight at the cut, as on the launcher
        cr.clip()
        if self.shadow:
            cr.set_source_rgba(0, 0, 0, 0.22)
            cr.move_to(x + 1, y + 3)
            PangoCairo.show_layout(cr, lay)
        cr.set_source_rgba(*self.ink, 0.95)
        cr.move_to(x, y)
        PangoCairo.show_layout(cr, lay)
        cr.restore()
        suffix_end = self._draw_suffix(cr, ink, x, 0)
        # the gold line on the cut: from the first digit, on to the right
        right = (self.line_w + 1) if self.line_w else (a.width if self.to_edge else ink.width + 2)
        right = min(a.width, max(right, suffix_end + 2))      # the line runs on under AM / PM
        h, r = self.line, self.line / 2
        top = cut - 1
        cr.set_source_rgb(*self.accent)
        cr.new_sub_path()
        cr.arc(1 + r, top + r, r, 1.5708, 4.7124)
        cr.arc(right - r, top + r, r, 4.7124, 1.5708)
        cr.close_path()
        cr.fill()
        return False
