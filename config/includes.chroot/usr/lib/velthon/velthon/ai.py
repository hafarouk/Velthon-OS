"""VELTHON AI: ask any AI service you choose, from the desktop or its own window.

Providers (Settings › AI): Anthropic Claude, OpenAI ChatGPT, Google Gemini, Mistral, OpenRouter (many models with one
key), or Ollama running on this laptop (free, private, no key). Your key is kept in ~/.config/velthon/ai.json,
readable only by you, and is sent only to the provider you picked.

  velthon-ai                 the chat window
  velthon-ai --ask "text"    the window, asking straight away (the desktop's Ask AI box)
"""
import json
import os
import sys
import threading
import urllib.error
import urllib.request

AI_FILE = os.path.join(os.path.expanduser("~"), ".config", "velthon", "ai.json")

# id, name, default model, needs a key, where to get a key
PROVIDERS = [
    ("anthropic", "Anthropic Claude", "claude-sonnet-5-5", True, "console.anthropic.com"),
    ("openai", "OpenAI ChatGPT", "gpt-4o-mini", True, "platform.openai.com/api-keys"),
    ("gemini", "Google Gemini", "gemini-2.5-flash", True, "aistudio.google.com/apikey"),
    ("mistral", "Mistral", "mistral-small-latest", True, "console.mistral.ai"),
    ("openrouter", "OpenRouter (many AI models, one key)", "openrouter/auto", True, "openrouter.ai/keys"),
    ("ollama", "Ollama on this laptop (free, private)", "llama3.2", False, "ollama.com"),
]
SYSTEM = "You are VELTHON AI, a helpful assistant on a VELTHON laptop. Answer clearly and briefly."


def load():
    try:
        return json.load(open(AI_FILE))
    except Exception:
        return {"provider": "", "keys": {}, "models": {}}


def save(cfg):
    os.makedirs(os.path.dirname(AI_FILE), exist_ok=True)
    fd = os.open(AI_FILE + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(cfg, f, indent=1)
    os.replace(AI_FILE + ".tmp", AI_FILE)
    os.chmod(AI_FILE, 0o600)


def provider_info(pid):
    return next((p for p in PROVIDERS if p[0] == pid), None)


def ready():
    """(True, name) when a provider is set up; (False, why) otherwise."""
    cfg = load()
    p = provider_info(cfg.get("provider", ""))
    if not p:
        return False, "Choose an AI service in Settings › AI."
    if p[3] and not cfg.get("keys", {}).get(p[0]):
        return False, f"Add your {p[1]} key in Settings › AI."
    return True, p[1]


def _post(url, body, headers, timeout=90):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode())
            msg = msg.get("error", msg)
            msg = msg.get("message", msg) if isinstance(msg, dict) else msg
        except Exception:
            msg = e.reason
        raise RuntimeError(f"{e.code}: {msg}")


def ask(messages):
    """messages: [{"role": "user"|"assistant", "content": text}]. Returns the reply text (raises on errors)."""
    cfg = load()
    pid = cfg.get("provider", "")
    p = provider_info(pid)
    if not p:
        raise RuntimeError("Choose an AI service in Settings › AI.")
    key = cfg.get("keys", {}).get(pid, "")
    model = cfg.get("models", {}).get(pid) or p[2]
    if p[3] and not key:
        raise RuntimeError(f"Add your {p[1]} key in Settings › AI.")
    if pid == "anthropic":
        j = _post("https://api.anthropic.com/v1/messages",
                  {"model": model, "max_tokens": 1500, "system": SYSTEM, "messages": messages},
                  {"x-api-key": key, "anthropic-version": "2023-06-01"})
        return "".join(b.get("text", "") for b in j.get("content", []) if b.get("type") == "text").strip()
    if pid == "gemini":
        contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in messages]
        j = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                  {"contents": contents, "systemInstruction": {"parts": [{"text": SYSTEM}]}}, {"x-goog-api-key": key})
        return "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"]).strip()
    if pid == "ollama":
        j = _post("http://127.0.0.1:11434/api/chat",
                  {"model": model, "stream": False, "messages": [{"role": "system", "content": SYSTEM}] + messages}, {}, timeout=300)
        return j["message"]["content"].strip()
    url = {"openai": "https://api.openai.com/v1/chat/completions",
           "mistral": "https://api.mistral.ai/v1/chat/completions",
           "openrouter": "https://openrouter.ai/api/v1/chat/completions"}[pid]
    extra = {"HTTP-Referer": "https://velthon.tech", "X-Title": "VELTHON OS"} if pid == "openrouter" else {}
    j = _post(url, {"model": model, "messages": [{"role": "system", "content": SYSTEM}] + messages},
              {"Authorization": f"Bearer {key}", **extra})
    return j["choices"][0]["message"]["content"].strip()


# ------------------------------------------------------------------ the chat window
def main():
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk, Pango
    sys.path.insert(0, "/usr/lib/velthon")
    from velthon import common as C

    GLib.set_prgname("velthon-ai")
    t = C.theme()
    C.apply_css(f"""
    .ai-win {{ background: {t['bg']}; }}
    .ai-me {{ background: alpha({t['accent']}, 0.18); color: {t['text']}; border-radius: 14px; padding: 8px 12px; }}
    .ai-it {{ background: {t['card']}; color: {t['text']}; border: 1px solid {t['edge']}; border-radius: 14px; padding: 8px 12px; }}
    .ai-who {{ color: {t['muted']}; font-size: 11px; }}
    .ai-hint {{ color: {t['muted']}; }}
    """)
    win = Gtk.Window(title="VELTHON AI")
    win.set_default_size(620, 640)
    win.get_style_context().add_class("ai-win")
    win.connect("destroy", Gtk.main_quit)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    box.set_border_width(14)
    win.add(box)
    ok, who = ready()
    head = Gtk.Label(label=("Asking " + who) if ok else who, xalign=0)
    head.get_style_context().add_class("ai-hint")
    box.pack_start(head, False, False, 0)
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    chat = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    scroll.add(chat)
    box.pack_start(scroll, True, True, 0)
    row = Gtk.Box(spacing=8)
    entry = Gtk.Entry(placeholder_text="Ask anything…")
    send = Gtk.Button(label="Ask")
    send.get_style_context().add_class("suggested-action")
    setup = Gtk.Button(label="Settings › AI")
    setup.connect("clicked", lambda *_: C.run("velthon-settings", "ai"))
    row.pack_start(entry, True, True, 0)
    row.pack_start(send, False, False, 0)
    row.pack_start(setup, False, False, 0)
    box.pack_start(row, False, False, 0)
    history = []

    def bubble(text, mine):
        lab = Gtk.Label(label=text, xalign=0)
        lab.set_line_wrap(True)
        lab.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        lab.set_selectable(True)
        lab.set_max_width_chars(70)
        lab.get_style_context().add_class("ai-me" if mine else "ai-it")
        lab.set_halign(Gtk.Align.END if mine else Gtk.Align.START)
        chat.pack_start(lab, False, False, 0)
        chat.show_all()
        GLib.idle_add(lambda: scroll.get_vadjustment().set_value(scroll.get_vadjustment().get_upper()) or False)
        return lab

    def go(*_):
        q = entry.get_text().strip()
        if not q:
            return
        entry.set_text("")
        bubble(q, True)
        history.append({"role": "user", "content": q})
        wait = bubble("…", False)
        send.set_sensitive(False)

        def work():
            try:
                a = ask(history)
                history.append({"role": "assistant", "content": a})
            except Exception as e:
                a = f"It couldn't answer: {e}"
                history.pop()
            GLib.idle_add(done, a)

        def done(a):
            wait.set_text(a or "(no answer)")
            send.set_sensitive(True)
            entry.grab_focus()
            return False
        threading.Thread(target=work, daemon=True).start()

    entry.connect("activate", go)
    send.connect("clicked", go)
    win.show_all()
    entry.grab_focus()
    if "--ask" in sys.argv[:-1]:
        entry.set_text(sys.argv[sys.argv.index("--ask") + 1])
        go()
    Gtk.main()


if __name__ == "__main__":
    main()
