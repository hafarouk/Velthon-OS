"""Official versions of well-known apps, so App Center can put the real one first.

Many store results are made by other people (a "ChatGPT Desktop" from someone who isn't OpenAI). For the apps people
look for most, this list says who really makes them and the official ways to have them on VELTHON:
  web    the maker's own website, added as an app (its own window, in All Apps and the Dock)
  play   its Google Play id (the Android app, through Google Play on VELTHON)
Store results whose publisher the store has verified (Flathub's and Snap Store's checks) are official too.
"""
import re

# key words people type -> (name, maker, website, Google Play id or "")
OFFICIAL = {
    "chatgpt": ("ChatGPT", "OpenAI", "https://chatgpt.com", "com.openai.chatgpt"),
    "openai": ("ChatGPT", "OpenAI", "https://chatgpt.com", "com.openai.chatgpt"),
    "claude": ("Claude", "Anthropic", "https://claude.ai", "com.anthropic.claude"),
    "gemini": ("Gemini", "Google", "https://gemini.google.com", "com.google.android.apps.bard"),
    "copilot": ("Microsoft Copilot", "Microsoft", "https://copilot.microsoft.com", "com.microsoft.copilot"),
    "perplexity": ("Perplexity", "Perplexity AI", "https://www.perplexity.ai", "ai.perplexity.app.android"),
    "spotify": ("Spotify", "Spotify AB", "https://open.spotify.com", "com.spotify.music"),
    "whatsapp": ("WhatsApp", "WhatsApp (Meta)", "https://web.whatsapp.com", "com.whatsapp"),
    "telegram": ("Telegram", "Telegram", "https://web.telegram.org", "org.telegram.messenger"),
    "messenger": ("Messenger", "Meta", "https://www.messenger.com", "com.facebook.orca"),
    "instagram": ("Instagram", "Meta", "https://www.instagram.com", "com.instagram.android"),
    "facebook": ("Facebook", "Meta", "https://www.facebook.com", "com.facebook.katana"),
    "tiktok": ("TikTok", "TikTok", "https://www.tiktok.com", "com.zhiliaoapp.musically"),
    "youtube": ("YouTube", "Google", "https://www.youtube.com", "com.google.android.youtube"),
    "netflix": ("Netflix", "Netflix", "https://www.netflix.com", "com.netflix.mediaclient"),
    "zoom": ("Zoom Workplace", "Zoom", "https://app.zoom.us/wc", "us.zoom.videomeetings"),
    "teams": ("Microsoft Teams", "Microsoft", "https://teams.microsoft.com", "com.microsoft.teams"),
    "outlook": ("Outlook", "Microsoft", "https://outlook.office.com/mail", "com.microsoft.office.outlook"),
    "word": ("Microsoft Word", "Microsoft", "https://www.office.com/launch/word", "com.microsoft.office.word"),
    "excel": ("Microsoft Excel", "Microsoft", "https://www.office.com/launch/excel", "com.microsoft.office.excel"),
    "powerpoint": ("Microsoft PowerPoint", "Microsoft", "https://www.office.com/launch/powerpoint", "com.microsoft.office.powerpoint"),
    "onenote": ("OneNote", "Microsoft", "https://www.onenote.com/notebooks", "com.microsoft.office.onenote"),
    "onedrive": ("OneDrive", "Microsoft", "https://onedrive.live.com", "com.microsoft.skydrive"),
    "slack": ("Slack", "Slack", "https://app.slack.com", "com.Slack"),
    "discord": ("Discord", "Discord", "https://discord.com/app", "com.discord"),
    "canva": ("Canva", "Canva", "https://www.canva.com", "com.canva.editor"),
    "notion": ("Notion", "Notion Labs", "https://www.notion.so", "notion.id"),
    "duolingo": ("Duolingo", "Duolingo", "https://www.duolingo.com", "com.duolingo"),
    "classroom": ("Google Classroom", "Google", "https://classroom.google.com", "com.google.android.apps.classroom"),
    "google classroom": ("Google Classroom", "Google", "https://classroom.google.com", "com.google.android.apps.classroom"),
    "gmail": ("Gmail", "Google", "https://mail.google.com", "com.google.android.gm"),
    "google drive": ("Google Drive", "Google", "https://drive.google.com", "com.google.android.apps.docs"),
    "dropbox": ("Dropbox", "Dropbox", "https://www.dropbox.com/home", "com.dropbox.android"),
    "khan academy": ("Khan Academy", "Khan Academy", "https://www.khanacademy.org", "org.khanacademy.android"),
    "quizlet": ("Quizlet", "Quizlet", "https://quizlet.com", "com.quizlet.quizletandroid"),
    "trello": ("Trello", "Atlassian", "https://trello.com", "com.trello"),
    "grammarly": ("Grammarly", "Grammarly", "https://app.grammarly.com", ""),
    "figma": ("Figma", "Figma", "https://www.figma.com", "com.figma.mirror"),
}


def lookup(q):
    """The official entry for what someone typed ("chatgpt", "ChatGPT desktop", "spotify music"…), or None."""
    ql = re.sub(r"\s+", " ", (q or "").strip().lower())
    if not ql:
        return None
    if ql in OFFICIAL:
        return OFFICIAL[ql]
    for k in sorted(OFFICIAL, key=len, reverse=True):
        if re.search(r"\b" + re.escape(k) + r"\b", ql):
            return OFFICIAL[k]
    return None


def is_official(result, entry=None):
    """True when a store result is the maker's own: the store verified its publisher, or the publisher is the maker."""
    if result.get("verified"):
        return True
    if entry:
        maker = (result.get("maker") or "").lower()
        return bool(maker) and entry[1].split(" (")[0].lower() in maker
    return False


def same_app(result, entry):
    """A result that looks like this app (by name), official or not."""
    n = (result.get("name") or "").lower()
    k = entry[0].lower()
    return k in n or n in k
