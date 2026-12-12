"""What's new in VELTHON: the release notes that travel inside each update (the velthon-os package's description,
which apt checks against VELTHON's signing key), for the update notice and Settings › Software updates.

python3 whatsnew.py available   → "VERSION" then the notes of the update waiting to be installed (nothing if none)
python3 whatsnew.py installed   → "VERSION" then the notes of the version on this laptop"""
import subprocess
import sys

MARK = "What's new in this update:"


def _run(*cmd):
    try:
        return subprocess.run(list(cmd), capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return ""


def versions():
    """(installed, candidate) versions of velthon-os, '' when unknown."""
    inst = cand = ""
    for line in _run("apt-cache", "policy", "velthon-os").splitlines():
        line = line.strip()
        if line.startswith("Installed:"):
            inst = line.split(":", 1)[1].strip()
        elif line.startswith("Candidate:"):
            cand = line.split(":", 1)[1].strip()
    return ("" if inst == "(none)" else inst), ("" if cand == "(none)" else cand)


def parse(description):
    notes, on = [], False
    for line in description.splitlines():
        t = line.strip()
        if t == MARK:
            on = True
        elif on and t.startswith("- "):
            notes.append(t[2:].strip())
        elif on and t and not t.startswith("-"):
            break
    return notes


def notes_for(version):
    out = _run("apt-cache", "show", f"velthon-os={version}") if version else ""
    desc, on = [], False
    for line in out.splitlines():
        if line.startswith("Description"):
            on = True
            continue
        if on:
            if line and not line.startswith(" "):
                break
            desc.append(line)
    return parse("\n".join(desc))


def available():
    """(version, notes) of a newer VELTHON waiting to be installed, or (None, [])."""
    inst, cand = versions()
    if not cand or cand == inst:
        return None, []
    if subprocess.run(["dpkg", "--compare-versions", cand, "gt", inst or "0"]).returncode != 0:
        return None, []
    return cand, notes_for(cand)


def installed():
    inst, _ = versions()
    return inst, notes_for(inst) if inst else []


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "available"
    ver, notes = available() if which == "available" else installed()
    if ver:
        print(ver)
        for n in notes:
            print(n)


if __name__ == "__main__":
    main()
