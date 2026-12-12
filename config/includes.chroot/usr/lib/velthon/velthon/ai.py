"""VELTHON AI: ask any AI service you choose, from the desktop or its own window.

Providers (Settings › AI): Anthropic Claude, OpenAI ChatGPT, Google Gemini, Mistral, OpenRouter (many models with one
key), or Ollama running on this laptop (free, private, no key). Your key is kept in ~/.config/velthon/ai.json,
readable only by you, and is sent only to the provider you picked.

  velthon-ai                 the chat window
  velthon-ai --ask "text"    the window, asking straight away (the desktop's Ask AI box)
  velthon-ai --listen        the window, listening to your voice straight away (Super+Shift+J)

VELTHON AI can also do things on the laptop when you ask (open apps, Wi-Fi, volume, brightness, theme, timers,
to-dos, calendar events…), read answers aloud, take your voice, and summarise a document you attach."""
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
ACTIONS_HELP = """
You can also act on this laptop. When the person asks you to do something you can do, answer in one short sentence and
add one line per action, exactly in this form (nothing else on the line):
[[do: open <app name>]]            open an app, e.g. Firefox, Files, Calendar, Calculator, Terminal, LibreOffice Writer
[[do: web <search words>]]         search the web in the browser
[[do: settings <page>]]            open Settings: wifi, bluetooth, sound, display, appearance, dock, battery, security, ai, updates
[[do: wifi on|off]]   [[do: bluetooth on|off]]   [[do: night-light on|off]]   [[do: quiet on|off]]
[[do: volume <0-100>]]   [[do: mute]]   [[do: brightness <0-100>]]
[[do: theme dark|light]]
[[do: timer <minutes>]]            start a countdown that rings at the end
[[do: todo <text>]]                add to the to-do list on the desktop
[[do: note <text>]]                pin an important note on the desktop
[[do: event <YYYY-MM-DD> <HH:MM> <title>]]   add to the calendar (today is {today})
[[do: lock]]   [[do: sleep]]   [[do: restart]]   [[do: shutdown]]   [[do: screenshot]]
Only use actions the person asked for. Never invent other action names."""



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


def system_prompt():
    import datetime
    if load().get("actions", True):
        return SYSTEM + ACTIONS_HELP.replace("{today}", datetime.date.today().strftime("%A %Y-%m-%d"))
    return SYSTEM


def ask(messages, on_text=None):
    """messages: [{"role": "user"|"assistant", "content": text}]. Returns the reply text (raises on errors).
    on_text(text_so_far, note) is called while a private (Ollama) answer is being written, so the window can show it."""
    sysp = system_prompt()        # the prompt in use for this question (with the laptop actions when they are on)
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
                  {"model": model, "max_tokens": 1500, "system": sysp, "messages": messages},
                  {"x-api-key": key, "anthropic-version": "2023-06-01"})
        return "".join(b.get("text", "") for b in j.get("content", []) if b.get("type") == "text").strip()
    if pid == "gemini":
        contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in messages]
        j = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                  {"contents": contents, "systemInstruction": {"parts": [{"text": sysp}]}}, {"x-goog-api-key": key})
        return "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"]).strip()
    if pid == "ollama":
        return _ollama(model, [{"role": "system", "content": sysp}] + messages, on_text)
    url = {"openai": "https://api.openai.com/v1/chat/completions",
           "mistral": "https://api.mistral.ai/v1/chat/completions",
           "openrouter": "https://openrouter.ai/api/v1/chat/completions"}[pid]
    extra = {"HTTP-Referer": "https://velthon.tech", "X-Title": "VELTHON OS"} if pid == "openrouter" else {}
    j = _post(url, {"model": model, "messages": [{"role": "system", "content": sysp}] + messages},
              {"Authorization": f"Bearer {key}", **extra})
    return j["choices"][0]["message"]["content"].strip()


# ------------------------------------------------------------------ sign in instead of a key (OpenRouter)
FREE_PREFERRED = ["meta-llama/llama-3.3-70b-instruct:free", "google/gemini-2.0-flash-exp:free",
                  "deepseek/deepseek-chat-v3-0324:free", "mistralai/mistral-small-3.1-24b-instruct:free"]


def free_model():
    """A model OpenRouter offers free of charge today (the list changes), or its automatic choice."""
    try:
        with urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=20) as r:
            ids = [m.get("id", "") for m in json.loads(r.read().decode()).get("data", [])]
    except Exception:
        return "openrouter/auto"
    free = [i for i in ids if i.endswith(":free")]
    return next((m for m in FREE_PREFERRED if m in free), free[0] if free else "openrouter/auto")


def openrouter_signin(timeout=600):
    """Sign in on OpenRouter's own page (Google, GitHub or email) in the browser. OpenRouter hands this laptop a key
    for VELTHON (OAuth with PKCE: the password never passes through VELTHON). Returns the key, or raises."""
    import base64, hashlib, http.server, secrets, socket, subprocess, urllib.parse
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    got = {}

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if "code" in q:
                got["code"] = q["code"][0]
            page = ("<html><body style='font-family:sans-serif;background:#111;color:#eee;text-align:center;padding-top:20vh'>"
                    "<h2 style='font-weight:400'>Signed in to VELTHON AI</h2><p>You can close this tab and go back to VELTHON.</p>"
                    "</body></html>")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(page.encode())

    port = 3000
    try:
        srv = http.server.HTTPServer(("127.0.0.1", port), H)
    except OSError:
        srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        port = srv.server_address[1]
    srv.timeout = 2
    url = "https://openrouter.ai/auth?" + urllib.parse.urlencode(
        {"callback_url": f"http://localhost:{port}/", "code_challenge": challenge, "code_challenge_method": "S256"})
    subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    import time
    end = time.time() + timeout
    try:
        while "code" not in got and time.time() < end:
            srv.handle_request()
    finally:
        srv.server_close()
    if "code" not in got:
        raise RuntimeError("Sign-in wasn't finished. Try again.")
    j = _post("https://openrouter.ai/api/v1/auth/keys",
              {"code": got["code"], "code_verifier": verifier, "code_challenge_method": "S256"}, {})
    key = j.get("key")
    if not key:
        raise RuntimeError("OpenRouter didn't hand over a key. Try again.")
    cfg = load()
    cfg["provider"] = "openrouter"
    cfg.setdefault("keys", {})["openrouter"] = key
    cfg.setdefault("models", {})["openrouter"] = free_model()
    save(cfg)
    return key


def _ollama(model, messages, on_text=None):
    """Free, private AI on this laptop. Checks Ollama is running and the model is downloaded, then streams the answer
    word by word (on a slow laptop the first answer can take minutes while the model loads; the window says so)."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=8) as r:
            have = [m.get("name", "") for m in json.loads(r.read().decode()).get("models", [])]
    except Exception:
        raise RuntimeError("The private AI (Ollama) isn't running. Restart the laptop, or reinstall it in Settings › AI.")
    ok = model in have or (":" not in model and any(h.split(":")[0] == model for h in have))
    if not ok:
        raise RuntimeError(f"The model {model} isn't downloaded yet. In Settings › AI, pick a model and click "
                           "“Download and use” (the small one is the quickest on this laptop).")
    if on_text:
        on_text("", "Loading the AI model into memory… the first answer on this laptop can take a few minutes.")
    body = {"model": model, "stream": True, "messages": messages, "keep_alive": "5m",
            "options": {"num_ctx": 2048, "num_thread": max(1, (os.cpu_count() or 2))}}
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    text = ""
    with urllib.request.urlopen(req, timeout=900) as r:
        for line in r:
            try:
                j = json.loads(line.decode())
            except ValueError:
                continue
            if j.get("error"):
                raise RuntimeError(j["error"])
            text += j.get("message", {}).get("content", "")
            if on_text and text:
                on_text(text, None)
            if j.get("done"):
                break
    return text.strip()


# ------------------------------------------------------------------ doing things on the laptop
import re as _re
import subprocess as _sp

ACTION_RE = _re.compile(r"\[\[\s*do:\s*([a-z\-]+)\s*(.*?)\s*\]\]", _re.I)
NEEDS_YES = {"restart", "shutdown"}       # asked once more before they happen


def split_actions(text):
    """(answer without the action lines, [(name, argument), …])"""
    acts = [(m.group(1).lower(), m.group(2).strip()) for m in ACTION_RE.finditer(text)]
    clean = ACTION_RE.sub("", text)
    clean = "\n".join(l for l in clean.splitlines() if l.strip()) .strip()
    return clean, acts


def _run(*cmd):
    try:
        return _sp.run(list(cmd), stdout=_sp.DEVNULL, stderr=_sp.DEVNULL, timeout=20).returncode == 0
    except Exception:
        return False


def _bg(*cmd):
    try:
        _sp.Popen(list(cmd), stdout=_sp.DEVNULL, stderr=_sp.DEVNULL, start_new_session=True)
        return True
    except Exception:
        return False


def do_action(name, arg):
    """Carries out one action. Returns a short line for the chat ("✓ Opened Firefox")."""
    sys.path.insert(0, "/usr/lib/velthon")
    from velthon import common as C
    on = arg.lower() in ("on", "yes", "true", "1")
    try:
        if name == "open":
            q = arg.lower()
            apps = C.all_apps()
            hit = next((a for a in apps if a.get_display_name().lower() == q), None) or \
                next((a for a in apps if q in a.get_display_name().lower()), None) or \
                next((a for a in apps if q in C.app_id(a).lower()), None)
            if not hit:
                return f"✗ Couldn't find an app called {arg}"
            C.launch(hit)
            return f"✓ Opened {hit.get_display_name()}"
        if name == "web":
            import urllib.parse
            _bg("xdg-open", "https://duckduckgo.com/?q=" + urllib.parse.quote(arg))
            return f"✓ Searched the web for “{arg}”"
        if name == "settings":
            _bg("velthon-settings", arg.lower().split()[0] if arg else "")
            return f"✓ Opened Settings › {arg or 'Settings'}"
        if name == "wifi":
            _run("nmcli", "radio", "wifi", "on" if on else "off")
            return f"✓ Wi-Fi {'on' if on else 'off'}"
        if name == "bluetooth":
            _run("bluetoothctl", "power", "on" if on else "off")
            return f"✓ Bluetooth {'on' if on else 'off'}"
        if name == "night-light":
            if on:
                _bg("velthon-session", "night-light")
            else:
                _run("pkill", "-x", "wlsunset")
            return f"✓ Night light {'on' if on else 'off'}"
        if name == "quiet":
            _run("swaync-client", "-dn" if on else "-df")
            return f"✓ Quiet {'on' if on else 'off'}"
        if name == "volume":
            v = max(0, min(100, int(_re.sub(r"\D", "", arg) or 50)))
            _run("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0")
            _run("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{v}%")
            return f"✓ Volume {v}%"
        if name == "mute":
            _run("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1")
            return "✓ Sound muted"
        if name == "brightness":
            v = max(5, min(100, int(_re.sub(r"\D", "", arg) or 60)))
            _run("brightnessctl", "-q", "s", f"{v}%")
            return f"✓ Brightness {v}%"
        if name == "theme":
            dark = "dark" in arg.lower()
            pick = next((k for k, t in C.THEMES.items() if t.get("dark") == dark), None)
            if pick:
                C.save(theme=pick)
                _bg("velthon-session", "apply-theme")
            return f"✓ {C.THEMES[pick]['name'] if pick else 'Theme'} theme"
        if name == "timer":
            m = max(1, min(600, int(_re.sub(r"\D", "", arg) or 5)))
            import time
            _run("systemctl", "--user", "stop", "velthon-timer.timer", "velthon-timer.service")
            _run("systemd-run", "--user", "--unit=velthon-timer", f"--on-active={m}m", "notify-send", "-a", "VELTHON", "-u",
                 "critical", "Time's up", f"Your {m}-minute timer has finished.")
            os.makedirs(os.path.expanduser("~/.cache/velthon"), exist_ok=True)
            open(os.path.expanduser("~/.cache/velthon/timer-end"), "w").write(str(time.time() + m * 60))
            return f"✓ Timer set for {m} min"
        if name == "todo":
            f = os.path.expanduser("~/.local/share/velthon/todo.json")
            try:
                items = json.load(open(f))
            except Exception:
                items = []
            os.makedirs(os.path.dirname(f), exist_ok=True)
            json.dump(items + [arg[:120]], open(f, "w"))
            return f"✓ Added to your to-do list: {arg}"
        if name == "note":
            C.save(today_note=arg[:500])
            return "✓ Pinned to the desktop"
        if name == "event":
            m = _re.match(r"(\d{4}-\d{2}-\d{2})\s+(\d{1,2}:\d{2})?\s*(.*)", arg)
            if not m:
                return "✗ Couldn't read the date"
            f = os.path.expanduser("~/.local/share/velthon/events.json")
            try:
                evs = json.load(open(f))
            except Exception:
                evs = {}
            evs.setdefault(m.group(1), []).append([m.group(2) or "", m.group(3) or "Event"])
            os.makedirs(os.path.dirname(f), exist_ok=True)
            json.dump(evs, open(f, "w"))
            return f"✓ Added to Calendar: {m.group(3)} on {m.group(1)} {m.group(2) or ''}".rstrip()
        if name == "lock":
            _bg("velthon-session", "lock")
            return "✓ Locked"
        if name == "sleep":
            _bg("sh", "-c", "sleep 2; velthon-session do-power suspend")
            return "✓ Going to sleep"
        if name == "screenshot":
            _bg("sh", "-c", "sleep 1; velthon-session screenshot")
            return "✓ Screenshot taken"
        if name == "restart":
            _bg("velthon-session", "do-power", "reboot")
            return "✓ Restarting"
        if name == "shutdown":
            _bg("velthon-session", "do-power", "poweroff")
            return "✓ Shutting down"
    except Exception as e:
        return f"✗ {name}: {e}"
    return f"✗ VELTHON AI can't do “{name}” yet"


# ------------------------------------------------------------------ documents
def read_document(path, limit=60000):
    """The text of a document to ask about: text files, Word (.docx), OpenDocument (.odt) and PDF."""
    low = path.lower()
    text = ""
    if low.endswith((".docx", ".odt")):
        import zipfile
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml" if low.endswith(".docx") else "content.xml").decode("utf-8", "ignore")
        xml = _re.sub(r"</w:p>|</text:p>|<text:line-break/>|</text:h>", "\n", xml)
        text = _re.sub(r"<[^>]+>", "", xml)
        import html
        text = html.unescape(text)
    elif low.endswith(".pdf"):
        try:
            text = _sp.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True, timeout=60).stdout
        except FileNotFoundError:
            raise RuntimeError("Reading PDFs needs the next VELTHON update.")
    else:
        with open(path, encoding="utf-8", errors="ignore") as f:
            text = f.read(limit + 1)
    text = _re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        raise RuntimeError("No text found in this file (a scanned PDF has only pictures).")
    return text[:limit] + ("\n[…the rest of the document was left out]" if len(text) > limit else "")


# ------------------------------------------------------------------ voice
REC_FILE = os.path.expanduser("~/.cache/velthon/voice.wav")


def record_start():
    os.makedirs(os.path.dirname(REC_FILE), exist_ok=True)
    try:
        os.remove(REC_FILE)
    except OSError:
        pass
    for cmd in (["pw-record", "--rate", "16000", "--channels", "1", "--format", "s16", REC_FILE],
                ["arecord", "-q", "-f", "S16_LE", "-r", "16000", "-c", "1", "-d", "60", REC_FILE]):
        try:
            return _sp.Popen(cmd, stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
        except FileNotFoundError:
            continue
    raise RuntimeError("No microphone recorder found.")


def transcribe(path=REC_FILE):
    """Speech to text with the chosen service (OpenAI or Gemini; another service's key works too if saved)."""
    import base64
    import uuid
    cfg = load()
    keys = cfg.get("keys", {})
    pid = cfg.get("provider", "")
    order = [pid] + [p for p in ("openai", "gemini") if p != pid]
    data = open(path, "rb").read()
    if len(data) < 8000:
        raise RuntimeError("Nothing was heard. Check the microphone in Settings › Sound.")
    for p in order:
        key = keys.get(p)
        if not key:
            continue
        if p == "openai":
            b = uuid.uuid4().hex
            body = (f"--{b}\r\nContent-Disposition: form-data; name=\"model\"\r\n\r\ngpt-4o-mini-transcribe\r\n"
                    f"--{b}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"voice.wav\"\r\n"
                    "Content-Type: audio/wav\r\n\r\n").encode() + data + f"\r\n--{b}--\r\n".encode()
            req = urllib.request.Request("https://api.openai.com/v1/audio/transcriptions", data=body,
                                         headers={"Authorization": f"Bearer {key}", "Content-Type": f"multipart/form-data; boundary={b}"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode()).get("text", "").strip()
        if p == "gemini":
            model = cfg.get("models", {}).get("gemini") or "gemini-2.5-flash"
            j = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                      {"contents": [{"role": "user", "parts": [
                          {"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(data).decode()}},
                          {"text": "Write down exactly what is said in this recording, in its own language. Only the words."}]}]},
                      {"x-goog-api-key": key})
            return "".join(x.get("text", "") for x in j["candidates"][0]["content"]["parts"]).strip()
    raise RuntimeError("Talking to VELTHON AI needs an OpenAI or Google Gemini key in Settings › AI "
                       "(it can be in addition to the service you chose).")


def speak(text):
    """Read an answer aloud (Settings › AI › Read answers aloud)."""
    _run("pkill", "-x", "espeak-ng")
    clean = _re.sub(r"[*#`_>]+", " ", text)[:1500]
    return _bg("espeak-ng", "-s", "165", clean)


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
    doc_bar = Gtk.Box(spacing=8)
    doc_lab = Gtk.Label(xalign=0)
    doc_lab.get_style_context().add_class("ai-hint")
    doc_x = Gtk.Button(label="Remove")
    doc_bar.pack_start(doc_lab, True, True, 0)
    doc_bar.pack_start(doc_x, False, False, 0)
    doc_bar.set_no_show_all(True)
    box.pack_start(doc_bar, False, False, 0)
    row = Gtk.Box(spacing=8)
    attach = Gtk.Button(label="📎")
    mic = Gtk.Button(label="🎤 Talk")
    entry = Gtk.Entry(placeholder_text="Ask anything, or ask me to do something (open Firefox, set a 10-minute timer…)")
    send = Gtk.Button(label="Ask")
    send.get_style_context().add_class("suggested-action")
    setup = Gtk.Button(label="Settings › AI")
    setup.connect("clicked", lambda *_: C.run("velthon-settings", "ai"))
    row.pack_start(attach, False, False, 0)
    row.pack_start(entry, True, True, 0)
    row.pack_start(mic, False, False, 0)
    row.pack_start(send, False, False, 0)
    row.pack_start(setup, False, False, 0)
    box.pack_start(row, False, False, 0)
    history = []
    doc = {"name": None, "text": None}
    rec = {"p": None, "t": None}

    def set_doc(name, text):
        doc["name"], doc["text"] = name, text
        if name:
            doc_lab.set_text(f"📄 {name} is attached: ask about it, e.g. \u201cSummarise this\u201d")
            doc_bar.show_all()
            entry.set_placeholder_text("Summarise this, or ask a question about the document")
        else:
            doc_bar.hide()
            entry.set_placeholder_text("Ask anything, or ask me to do something (open Firefox, set a 10-minute timer…)")
    doc_x.connect("clicked", lambda *_: set_doc(None, None))

    def pick_doc(*_):
        fc = Gtk.FileChooserDialog(title="Attach a document", transient_for=win, action=Gtk.FileChooserAction.OPEN)
        fc.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Attach", Gtk.ResponseType.OK)
        flt = Gtk.FileFilter()
        flt.set_name("Documents (PDF, Word, text…)")
        for pat in ("*.pdf", "*.docx", "*.odt", "*.txt", "*.md", "*.csv", "*.html", "*.json", "*.py", "*.log"):
            flt.add_pattern(pat)
        fc.add_filter(flt)
        fc.set_current_folder(os.path.expanduser("~/Documents") if os.path.isdir(os.path.expanduser("~/Documents")) else os.path.expanduser("~"))
        r = fc.run()
        path = fc.get_filename()
        fc.destroy()
        if r == Gtk.ResponseType.OK and path:
            try:
                set_doc(os.path.basename(path), read_document(path))
            except Exception as e:
                bubble(f"Couldn't read that file: {e}", False)
    attach.connect("clicked", pick_doc)

    def mic_click(*_):
        if rec["p"] is None:
            try:
                rec["p"] = record_start()
            except Exception as e:
                bubble(str(e), False)
                return
            mic.set_label("■ Stop")
            head.set_text("Listening… click Stop when you've finished (up to a minute)")
            rec["t"] = GLib.timeout_add_seconds(60, lambda: (mic_click(), False)[1])
            return
        if rec["t"]:
            GLib.source_remove(rec["t"])
            rec["t"] = None
        rec["p"].terminate()
        rec["p"].wait()
        rec["p"] = None
        mic.set_label("🎤 Talk")
        mic.set_sensitive(False)
        head.set_text("Writing down what you said…")

        def work():
            try:
                txt = transcribe()
                err = None
            except Exception as e:
                txt, err = "", str(e)
            GLib.idle_add(heard, txt, err)
        threading.Thread(target=work, daemon=True).start()

    def heard(txt, err):
        mic.set_sensitive(True)
        ok2, who2 = ready()
        head.set_text(("Asking " + who2) if ok2 else who2)
        if err:
            bubble(err, False)
        elif txt:
            entry.set_text(txt)
            go()
        return False
    mic.connect("clicked", mic_click)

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
        bubble(q + (f"\n📄 {doc['name']}" if doc["name"] else ""), True)
        content = q if not doc["text"] else f"Here is the document \u201c{doc['name']}\u201d:\n\n{doc['text']}\n\n{q}"
        history.append({"role": "user", "content": content})
        if doc["text"]:
            set_doc(None, None)      # sent once; later questions keep it in the conversation
        wait = bubble("…", False)
        send.set_sensitive(False)
        send.set_label("Thinking…")

        def partial(text, note):
            GLib.idle_add(wait.set_text, note or (text + " …"))

        def work():
            try:
                a = ask(history, on_text=partial)
                history.append({"role": "assistant", "content": a})
            except Exception as e:
                a = f"It couldn't answer: {e}"
                history.pop()
            GLib.idle_add(done, a)

        def done(a):
            text, acts = split_actions(a or "")
            wait.set_text(text or ("Done." if acts else "(no answer)"))
            for name, arg in acts:
                if name in NEEDS_YES:
                    ask_yes(name, arg)
                else:
                    bubble(do_action(name, arg), False).get_style_context().add_class("ai-hint")
            if load().get("speak") and text:
                speak(text)
            send.set_sensitive(True)
            send.set_label("Ask")
            entry.grab_focus()
            if os.environ.get("VELTHON_TEST_AI_Q"):
                try:
                    os.makedirs(os.path.expanduser("~/.cache/velthon"), exist_ok=True)
                    open(os.path.expanduser("~/.cache/velthon/ai-test.txt"), "w").write(wait.get_text())
                except OSError:
                    pass
            return False

        threading.Thread(target=work, daemon=True).start()

    def ask_yes(name, arg):
        b = Gtk.Box(spacing=8)
        lab = Gtk.Label(label=f"{'Restart' if name == 'restart' else 'Shut down'} the laptop now? Save your work first.", xalign=0)
        yes = Gtk.Button(label="Restart" if name == "restart" else "Shut down")
        yes.get_style_context().add_class("destructive-action")
        no = Gtk.Button(label="Not now")
        yes.connect("clicked", lambda *_: (do_action(name, arg), b.destroy()))
        no.connect("clicked", lambda *_: b.destroy())
        for w in (lab, yes, no):
            b.pack_start(w, w is lab, w is lab, 0)
        chat.pack_start(b, False, False, 0)
        chat.show_all()

    entry.connect("activate", go)
    send.connect("clicked", go)
    win.show_all()
    entry.grab_focus()
    if "--ask" in sys.argv[:-1]:
        entry.set_text(sys.argv[sys.argv.index("--ask") + 1])
        go()
    if "--listen" in sys.argv:
        GLib.timeout_add(400, lambda: (mic_click(), False)[1])
    Gtk.main()


if __name__ == "__main__":
    main()
