/* VELTHON: shows the on-screen keyboard when any app's text box gets the focus (tablet mode).
 *
 * The desktop (labwc) tells an "input method" when a text box in any app is focused or left (Wayland's
 * input-method-v2 / text-input-v3: Chrome, Firefox, GTK and Qt apps all use it). This small program is that input
 * method: it only listens, and runs `velthon-keyboard show` / `hide`. The keys are then typed by VELTHON's keyboard.
 * Started and stopped with tablet mode (tablet.py).
 * © 2026 VELTHON.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <wayland-client.h>
#include "input-method-unstable-v2-client-protocol.h"

static struct wl_seat *seat;
static struct zwp_input_method_manager_v2 *manager;
static int pending, active;

static void global(void *d, struct wl_registry *r, uint32_t name, const char *iface, uint32_t ver) {
    (void)d; (void)ver;
    if (!strcmp(iface, wl_seat_interface.name) && !seat)
        seat = wl_registry_bind(r, name, &wl_seat_interface, 1);
    else if (!strcmp(iface, zwp_input_method_manager_v2_interface.name))
        manager = wl_registry_bind(r, name, &zwp_input_method_manager_v2_interface, 1);
}
static void global_remove(void *d, struct wl_registry *r, uint32_t name) { (void)d; (void)r; (void)name; }
static const struct wl_registry_listener reg = { global, global_remove };

static void on_activate(void *d, struct zwp_input_method_v2 *im) { (void)d; (void)im; pending = 1; }
static void on_deactivate(void *d, struct zwp_input_method_v2 *im) { (void)d; (void)im; pending = 0; }
static void on_surrounding(void *d, struct zwp_input_method_v2 *im, const char *t, uint32_t c, uint32_t a) {
    (void)d; (void)im; (void)t; (void)c; (void)a; }
static void on_cause(void *d, struct zwp_input_method_v2 *im, uint32_t c) { (void)d; (void)im; (void)c; }
static void on_content(void *d, struct zwp_input_method_v2 *im, uint32_t h, uint32_t p) {
    (void)d; (void)im; (void)h; (void)p; }
static void on_done(void *d, struct zwp_input_method_v2 *im) {
    (void)d; (void)im;
    if (pending == active) return;
    active = pending;
    /* a text box left: hide a second later, unless a text box took the focus again in between (apps such as
     * Chrome drop and take it back while you type, e.g. when the address bar opens its suggestions), or a key on
     * VELTHON's keyboard was pressed in the last 2 seconds (then the finger is still typing) */
    if (active)
        system("touch \"$XDG_RUNTIME_DIR/velthon-im-active\"; velthon-keyboard show >/dev/null 2>&1 &");
    else
        system("rm -f \"$XDG_RUNTIME_DIR/velthon-im-active\"; (sleep 1; [ -e \"$XDG_RUNTIME_DIR/velthon-im-active\" ]"
               " || [ -n \"$(find \"$XDG_RUNTIME_DIR/velthon-osk-press\" -newermt '-2 seconds' 2>/dev/null)\" ]"
               " || velthon-keyboard hide) >/dev/null 2>&1 &");
}
static void on_unavailable(void *d, struct zwp_input_method_v2 *im) {
    (void)d; (void)im;
    fprintf(stderr, "velthon-imwatch: another input method is running\n");
    exit(3);
}
static const struct zwp_input_method_v2_listener iml = {
    on_activate, on_deactivate, on_surrounding, on_cause, on_content, on_done, on_unavailable };

int main(void) {
    struct wl_display *dpy = wl_display_connect(NULL);
    if (!dpy) { fprintf(stderr, "velthon-imwatch: no Wayland desktop\n"); return 1; }
    struct wl_registry *r = wl_display_get_registry(dpy);
    wl_registry_add_listener(r, &reg, NULL);
    wl_display_roundtrip(dpy);
    if (!seat || !manager) { fprintf(stderr, "velthon-imwatch: the desktop has no input-method support\n"); return 2; }
    struct zwp_input_method_v2 *im = zwp_input_method_manager_v2_get_input_method(manager, seat);
    zwp_input_method_v2_add_listener(im, &iml, NULL);
    while (wl_display_dispatch(dpy) != -1) {}
    return 0;
}
