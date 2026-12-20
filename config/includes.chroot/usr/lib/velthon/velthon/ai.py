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

# id, name, default model (own key), needs a key, where to get a key
PROVIDERS = [
    ("openai", "ChatGPT (OpenAI)", "gpt-4.1-mini", True, "platform.openai.com/api-keys"),
    ("anthropic", "Claude (Anthropic)", "claude-sonnet-5-5", True, "console.anthropic.com"),
    ("gemini", "Gemini (Google)", "gemini-2.5-flash", True, "aistudio.google.com/apikey"),
    ("mistral", "Mistral", "mistral-small-latest", True, "console.mistral.ai"),
    ("openrouter", "Best free AI (chosen automatically)", "openrouter/auto", True, "openrouter.ai/keys"),
    ("ollama", "Private AI on this laptop (free, offline)", "llama3.2", False, "ollama.com"),
]
# The short name the desktop shows ("Ask ChatGPT…", the app's name in All Apps) — it follows the service you pick
SHORT = {"openai": "ChatGPT", "anthropic": "Claude", "gemini": "Gemini", "mistral": "Mistral", "openrouter": "AI",
         "ollama": "Private AI"}
# With sign-in, each service is reached through OpenRouter: its models there start with these names
OR_PREFIX = {"openai": "openai/", "anthropic": "anthropic/", "gemini": "google/", "mistral": "mistralai/", "openrouter": ""}
OR_DEFAULT = {"openai": "openai/gpt-4.1-mini", "anthropic": "anthropic/claude-sonnet-4.5", "gemini": "google/gemini-2.5-flash",
              "mistral": "mistralai/mistral-small-3.2-24b-instruct", "openrouter": "openrouter/auto"}
# Sign in with your own account on the service's official site (chatgpt.com, claude.ai…): no key, no OpenRouter.
# The Ask app and the desktop's Ask box open the official app window with your question.
WEB = {"openai": ("https://chatgpt.com/", "https://chatgpt.com/?q={q}", "https://chatgpt.com/auth/login"),
       "anthropic": ("https://claude.ai/new", "https://claude.ai/new?q={q}", "https://claude.ai/login"),
       "gemini": ("https://gemini.google.com/app", "", "https://gemini.google.com/app"),
       "mistral": ("https://chat.mistral.ai/chat", "https://chat.mistral.ai/chat?q={q}", "https://chat.mistral.ai/chat")}
SYSTEM = "You are {name}, the AI assistant on this VELTHON laptop. Answer clearly and briefly."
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
    old = load().get("provider")
    os.makedirs(os.path.dirname(AI_FILE), exist_ok=True)
    fd = os.open(AI_FILE + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(cfg, f, indent=1)
    os.replace(AI_FILE + ".tmp", AI_FILE)
    os.chmod(AI_FILE, 0o600)
    if cfg.get("provider") != old:
        write_launcher_name(cfg)


def provider_info(pid):
    return next((p for p in PROVIDERS if p[0] == pid), None)


def short_name(cfg=None):
    """"ChatGPT", "Claude", "Gemini"… — the name the desktop uses for the AI you picked ("AI" before you pick)."""
    cfg = cfg or load()
    return SHORT.get(cfg.get("provider", ""), "AI")


def signed_in(cfg=None):
    cfg = cfg or load()
    return bool(cfg.get("keys", {}).get("signin"))


def uses_web(pid, cfg=None):
    """True when this service is used with your own account on its official site — the default for ChatGPT, Claude,
    Gemini and Mistral. "Answers inside VELTHON" or "Use my own key" (Settings › AI › Advanced) turn it off."""
    cfg = cfg or load()
    return pid in WEB and cfg.get("via", {}).get(pid, "web") == "web"


def _browser_app(url):
    """Open a page as its own app window (Chrome or Chromium keep you signed in), else in the default browser."""
    import shutil
    import subprocess
    for b in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"):
        if shutil.which(b):
            subprocess.Popen([b, "--app=" + url], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
    subprocess.Popen(["xdg-open", url], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# the cookie that shows you are signed in on each site
SIGNED_COOKIE = {"openai": ("chatgpt.com", "__Secure-next-auth.session-token%"),
                 "anthropic": ("claude.ai", "sessionKey"),
                 "gemini": ("google.com", "__Secure-1PSID"),
                 "mistral": ("mistral.ai", "ory_session%")}


def web_signed_in(pid):
    """True when you are signed in to the AI's site: in My Desktop AI, Chrome, Chromium or Firefox."""
    import glob
    import sqlite3
    host, name = SIGNED_COOKIE.get(pid, ("", ""))
    if not host:
        return False
    home = os.path.expanduser("~")
    dbs = [(os.path.join(home, ".local/share/velthon/desktop-ai/cookies.sqlite"), "moz_cookies", "host")]
    dbs += [(p, "moz_cookies", "host") for p in glob.glob(home + "/.mozilla/firefox/*/cookies.sqlite")]
    dbs += [(p, "cookies", "host_key") for p in glob.glob(home + "/.config/google-chrome/*/Cookies")
            + glob.glob(home + "/.config/chromium/*/Cookies")]
    for db, table, col in dbs:
        if not os.path.exists(db):
            continue
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro&immutable=1", uri=True, timeout=1)
            n = con.execute(f"SELECT count(*) FROM {table} WHERE {col} LIKE ? AND name LIKE ?",
                            ("%" + host, name)).fetchone()[0]
            con.close()
            if n:
                return True
        except Exception:
            continue
    return False


def open_web(pid=None, question="", login=False, window=False):
    """Open ChatGPT (or Claude, Gemini, Mistral) in My Desktop AI, the panel on the right; window=True opens the
    site in its own browser window instead."""
    import urllib.parse
    import shutil
    pid = pid or load().get("provider", "")
    if not window and shutil.which("velthon-desktop-ai"):
        import subprocess
        args = ["velthon-desktop-ai"] + (["--ask", question] if question else ["--login"] if login else [])
        subprocess.Popen(args, start_new_session=True)
        return
    home, ask_url, login_url = WEB[pid]
    if login:
        _browser_app(login_url)
        return
    if question and ask_url:
        _browser_app(ask_url.replace("{q}", urllib.parse.quote(question)))
        return
    if question:               # this site cannot take a question in its address: it is on the clipboard, ready to paste
        try:
            import subprocess
            subprocess.run(["wl-copy", question], timeout=3)
            subprocess.Popen(["notify-send", "-a", "VELTHON", f"Ask {SHORT.get(pid, 'AI')}",
                              "Your question is copied: paste it with Ctrl+V."])
        except Exception:
            pass
    _browser_app(home)


def uses_signin(pid, cfg=None):
    """True when this service is reached by signing in (no key of your own): the default for every service but the
    private one. Your own key is used only when you chose "Use my own key" and typed one."""
    cfg = cfg or load()
    p = provider_info(pid)
    if not p or not p[3] or uses_web(pid, cfg):
        return False
    return not (cfg.get("via", {}).get(pid) == "key" and cfg.get("keys", {}).get(pid))


def model_for(pid, cfg=None):
    cfg = cfg or load()
    p = provider_info(pid)
    if uses_signin(pid, cfg):
        chosen = cfg.get("signin_models", {}).get(pid)
        if chosen:
            return chosen
        try:       # not chosen yet: the service's free model, from the list saved on this laptop (no waiting)
            return best_model(pid, net=False)
        except Exception:
            return OR_DEFAULT.get(pid, "openrouter/auto")
    return cfg.get("models", {}).get(pid) or (p[2] if p else "")


def ready():
    """(True, name) when the AI you picked can answer; (False, what to do) otherwise."""
    cfg = load()
    pid = cfg.get("provider", "")
    p = provider_info(pid)
    if not p:
        return False, "Choose an AI in Settings › AI."
    if uses_web(pid, cfg):
        return True, SHORT[pid]
    if p[3] and uses_signin(pid, cfg) and not signed_in(cfg):
        return False, f"Sign in to use {SHORT[pid]} (Settings › AI)."
    if p[3] and not uses_signin(pid, cfg) and not cfg.get("keys", {}).get(pid):
        return False, f"Add your {p[1]} key in Settings › AI."
    return True, SHORT[pid]


def write_launcher_name(cfg=None):
    """All Apps, the Dock and search show the AI app as "Ask ChatGPT" (or Claude, Gemini…): a copy of its launcher in
    your own apps folder carries the name of the AI you picked."""
    name = short_name(cfg)
    d = os.path.join(os.path.expanduser("~"), ".local", "share", "applications")
    try:
        src = open("/usr/share/applications/velthon-ai.desktop").read()
    except OSError:
        return
    out = []
    for line in src.splitlines():
        if line.startswith("Name="):
            line = "Name=My Desktop AI"
        elif line.startswith("Comment="):
            line = f"Comment={name if name != 'AI' else 'Your AI'} in a panel beside your apps"
        out.append(line)
    try:
        os.makedirs(d, exist_ok=True)
        tmp = os.path.join(d, "velthon-ai.desktop.tmp")
        open(tmp, "w").write("\n".join(out) + "\n")
        os.replace(tmp, os.path.join(d, "velthon-ai.desktop"))
    except OSError:
        pass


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
        if e.code == 402 or "credit" in str(msg).lower():
            raise RuntimeError("This model needs credit on your OpenRouter account (openrouter.ai/credits). "
                               "Pick a free model in Settings › AI, or add credit.")
        if e.code == 401:
            raise RuntimeError("The sign-in has expired or the key was turned off. Sign in again in Settings › AI.")
        raise RuntimeError(f"{e.code}: {msg}")


def system_prompt():
    import datetime
    base = SYSTEM.replace("{name}", short_name() if short_name() != "AI" else "the AI assistant")
    if load().get("actions", True):
        return base + ACTIONS_HELP.replace("{today}", datetime.date.today().strftime("%A %Y-%m-%d"))
    return SYSTEM


def ask(messages, on_text=None):
    """messages: [{"role": "user"|"assistant", "content": text}]. Returns the reply text (raises on errors).
    on_text(text_so_far, note) is called while a private (Ollama) answer is being written, so the window can show it."""
    sysp = system_prompt()        # the prompt in use for this question (with the laptop actions when they are on)
    cfg = load()
    pid = cfg.get("provider", "")
    if uses_web(pid, cfg):
        raise RuntimeError(f"{SHORT[pid]} answers on its own site with your account: press Ask to open it.")
    p = provider_info(pid)
    if not p:
        raise RuntimeError("Choose an AI in Settings › AI.")
    ok, why = ready()
    if not ok:
        raise RuntimeError(why)
    model = model_for(pid, cfg)
    if p[3] and uses_signin(pid, cfg):
        # signed in: every service is reached through OpenRouter with the key it handed this laptop
        j = _post("https://openrouter.ai/api/v1/chat/completions",
                  {"model": model, "messages": [{"role": "system", "content": sysp}] + messages},
                  {"Authorization": f"Bearer {cfg['keys']['signin']}", "HTTP-Referer": "https://velthon.tech", "X-Title": "VELTHON OS"})
        return j["choices"][0]["message"]["content"].strip()
    key = cfg.get("keys", {}).get(pid, "")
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


# ------------------------------------------------------------------ sign in instead of a key
# OpenAI, Anthropic and Google don't offer a sign-in that gives another app its own access. OpenRouter does: one sign-in
# (Google, GitHub or email, on OpenRouter's own page) hands this laptop a key that reaches ChatGPT, Claude, Gemini,
# Mistral and many free models. The person never copies a key.
MODELS_CACHE = os.path.join(os.path.expanduser("~"), ".cache", "velthon", "ai-models.json")


def all_models(max_age=86400, net=True):
    """OpenRouter's model list [(id, name, free)], kept for a day. net=False: only the saved list (never waits)."""
    import time
    try:
        if not net or time.time() - os.path.getmtime(MODELS_CACHE) < max_age:
            return [tuple(m) for m in json.load(open(MODELS_CACHE))]
    except Exception:
        if not net:
            return []
    try:
        with urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=20) as r:
            data = json.loads(r.read().decode()).get("data", [])
    except Exception:
        try:
            return [tuple(m) for m in json.load(open(MODELS_CACHE))]
        except Exception:
            return []
    out = []
    for m in data:
        mid = m.get("id", "")
        pr = m.get("pricing", {}) or {}
        free = mid.endswith(":free") or (str(pr.get("prompt", "1")) in ("0", "0.0") and str(pr.get("completion", "1")) in ("0", "0.0"))
        out.append((mid, m.get("name", mid), free))
    try:
        os.makedirs(os.path.dirname(MODELS_CACHE), exist_ok=True)
        json.dump(out, open(MODELS_CACHE, "w"))
    except OSError:
        pass
    return out


def models_for(pid, net=True):
    """The models of one service that sign-in can reach, free ones first: [(id, label, free)]."""
    pre = OR_PREFIX.get(pid)
    if pre is None:
        return []
    ms = all_models(net=net)
    if pid == "openrouter":
        ms = [m for m in ms if m[2]] + [("openrouter/auto", "Automatic (OpenRouter picks)", False)]
    else:
        ms = [m for m in ms if m[0].startswith(pre)]
    ms.sort(key=lambda m: (not m[2], m[1].lower()))
    out = []
    for mid, name, free in ms:
        name = name.split(": ", 1)[-1] if ": " in name else name
        out.append((mid, f"{name} · free" if free else f"{name} · needs credit", free))
    if not any(m[0] == OR_DEFAULT.get(pid) for m in out) and OR_DEFAULT.get(pid):
        out.append((OR_DEFAULT[pid], OR_DEFAULT[pid].split("/")[-1] + " · needs credit", False))
    return out


def best_model(pid, net=True):
    """What a fresh sign-in starts with: the service's own free model when it has one, else its standard model."""
    ms = models_for(pid, net)
    free = [m for m in ms if m[2]]
    if pid == "openrouter":
        pref = ["meta-llama/llama-3.3-70b-instruct:free", "deepseek/deepseek-chat-v3-0324:free"]
        return next((p for p in pref if any(m[0] == p for m in free)), free[0][0] if free else "openrouter/auto")
    return free[0][0] if free else OR_DEFAULT.get(pid, "openrouter/auto")


def signin(cancel=None, timeout=300):
    """Sign in on OpenRouter's page (Google, GitHub or email) in the browser. OpenRouter hands this laptop a key
    (OAuth with PKCE: the password never passes through VELTHON). cancel: a threading.Event that stops the wait.
    Keeps the AI you picked; returns the key, or raises."""
    import base64, hashlib, http.server, secrets, subprocess, time, urllib.parse
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    got = {}
    name = short_name()
    who = "the AI" if name == "AI" else name

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if "code" in q:
                got["code"] = q["code"][0]
            page = ("<html><body style='font-family:sans-serif;background:#F6F1E6;color:#141414;text-align:center;padding-top:20vh'>"
                    f"<h2 style='font-weight:400'>Signed in</h2><p>VELTHON can now ask {who}. You can close this tab.</p>"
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
    srv.timeout = 1
    url = "https://openrouter.ai/auth?" + urllib.parse.urlencode(
        {"callback_url": f"http://localhost:{port}/", "code_challenge": challenge, "code_challenge_method": "S256"})
    subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    end = time.time() + timeout
    try:
        while "code" not in got and time.time() < end:
            if cancel is not None and cancel.is_set():
                raise RuntimeError("CANCELLED")
            srv.handle_request()
    finally:
        srv.server_close()
    if "code" not in got:
        raise RuntimeError("The sign-in wasn't finished in 5 minutes. Try again.")
    j = _post("https://openrouter.ai/api/v1/auth/keys",
              {"code": got["code"], "code_verifier": verifier, "code_challenge_method": "S256"}, {})
    key = j.get("key")
    if not key:
        raise RuntimeError("The sign-in didn't finish on their side. Try again.")
    cfg = load()
    cfg.setdefault("keys", {})["signin"] = key
    pid = cfg.get("provider") or "openrouter"
    cfg["provider"] = pid
    if pid != "ollama":
        cfg.setdefault("via", {})[pid] = "signin"
        cfg.setdefault("signin_models", {}).setdefault(pid, best_model(pid))
    save(cfg)
    return key


def signout():
    cfg = load()
    cfg.get("keys", {}).pop("signin", None)
    save(cfg)


def openrouter_signin(timeout=300):     # older name, kept for anything that still calls it
    return signin(timeout=timeout)


def migrate():
    """Laptops that signed in before: that key was saved as the OpenRouter key; it is the sign-in key now."""
    cfg = load()
    if not cfg.get("web_v1"):      # once: ChatGPT, Claude, Gemini and Mistral now sign in on their own site by default
        via = cfg.get("via", {})
        for k in list(via):
            if k in WEB and via[k] == "signin":
                del via[k]
        cfg["web_v1"] = True
        save(cfg)
    if cfg.get("keys", {}).get("openrouter", "").startswith("sk-or-") and not cfg.get("keys", {}).get("signin") \
            and cfg.get("provider") == "openrouter" and not cfg.get("via", {}).get("openrouter"):
        cfg["keys"]["signin"] = cfg["keys"]["openrouter"]
        cfg.setdefault("signin_models", {})["openrouter"] = cfg.get("models", {}).get("openrouter") or "openrouter/auto"
        save(cfg)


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
    return f"✗ {short_name()} can't do “{name}” on this laptop yet"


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
    if keys.get("signin"):
        # signed in: Gemini hears the recording through the same sign-in (no extra key)
        mid = next((m[0] for m in models_for("gemini") if m[2] and "flash" in m[0]), "google/gemini-2.5-flash")
        j = _post("https://openrouter.ai/api/v1/chat/completions",
                  {"model": mid, "messages": [{"role": "user", "content": [
                      {"type": "text", "text": "Write down exactly what is said in this recording, in its own language. Only the words."},
                      {"type": "input_audio", "input_audio": {"data": base64.b64encode(data).decode(), "format": "wav"}}]}]},
                  {"Authorization": f"Bearer {keys['signin']}", "HTTP-Referer": "https://velthon.tech", "X-Title": "VELTHON OS"})
        return j["choices"][0]["message"]["content"].strip()
    raise RuntimeError("Talking needs you signed in (Settings › AI), or an OpenAI or Google Gemini key.")


def speak(text):
    """Read an answer aloud (Settings › AI › Read answers aloud)."""
    _run("pkill", "-x", "espeak-ng")
    clean = _re.sub(r"[*#`_>]+", " ", text)[:1500]
    return _bg("espeak-ng", "-s", "165", clean)


# ------------------------------------------------------------------ the chat window
def main():
    cfg = load()
    if not cfg.get("provider") and "--listen" not in sys.argv:
        # no AI chosen yet (a fresh laptop): My Desktop AI with ChatGPT, beside your windows, as agreed for "Ask AI"
        cfg["provider"] = "openai"
    if uses_web(cfg.get("provider", ""), cfg) and "--listen" not in sys.argv:
        # ChatGPT, Claude, Gemini or Mistral with your own account: the official app window, asking straight away
        q = sys.argv[sys.argv.index("--ask") + 1] if "--ask" in sys.argv[:-1] else ""
        open_web(cfg["provider"], q)
        return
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
    win = Gtk.Window(title="Ask " + short_name())
    win.set_default_size(620, 640)
    win.get_style_context().add_class("ai-win")
    win.connect("destroy", Gtk.main_quit)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    box.set_border_width(14)
    win.add(box)
    ok, who = ready()
    head = Gtk.Label(label=("Asking " + who) if ok else who, xalign=0)
    migrate()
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
        win.set_title("Ask " + short_name())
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
