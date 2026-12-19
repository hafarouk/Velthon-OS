#!/usr/bin/env python3
"""VELTHON start-up and shut-down sounds: original, synthesised here (no samples), © 2026 VELTHON.

Start-up: a bright rising motif (bell tones over a warm pad) that resolves on a major chord, about 3.2 s.
Shut-down: the same bell colour falling softly to rest, about 2.2 s.
Writes 48 kHz stereo WAV, then Ogg Vorbis with ffmpeg:
  config/includes.chroot/usr/share/sounds/velthon/{startup,shutdown}.oga
"""
import os
import subprocess
import wave

import numpy as np

SR = 48000
OUT = os.path.join(os.path.dirname(__file__), "..", "config/includes.chroot/usr/share/sounds/velthon")


def hz(note):
    """Note name like 'E5' to frequency."""
    names = {"C": -9, "C#": -8, "D": -7, "D#": -6, "E": -5, "F": -4, "F#": -3, "G": -2, "G#": -1, "A": 0, "A#": 1, "B": 2}
    n, o = note[:-1], int(note[-1])
    return 440.0 * 2 ** ((names[n] + (o - 4) * 12) / 12)


def bell(f, dur, amp=1.0, bright=1.0):
    """FM bell: a sine carrier with a decaying 3.5:1 modulator, soft attack, long tail."""
    t = np.arange(int(dur * SR)) / SR
    env = (1 - np.exp(-t * 180)) * np.exp(-t * 2.6)
    idx = bright * 2.2 * np.exp(-t * 5.0)
    sig = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * 3.5 * t))
    sig += 0.25 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * 4)        # a little octave shimmer
    return amp * env * sig


def pad(freqs, dur, amp=0.25):
    """Warm pad: slightly detuned saws, low-passed by a simple one-pole filter, slow swell."""
    t = np.arange(int(dur * SR)) / SR
    sig = np.zeros_like(t)
    for f in freqs:
        for d in (-0.15, 0.15):
            ph = (f * (1 + d / 100) * t) % 1.0
            sig += 2 * ph - 1
    sig /= max(1, 2 * len(freqs))
    out = np.zeros_like(sig)
    a = 0.035
    acc = 0.0
    for i in range(0, len(sig)):                       # one-pole low-pass (small loop; runs once at build)
        acc += a * (sig[i] - acc)
        out[i] = acc
    env = np.minimum(1, t / (dur * 0.35)) * np.minimum(1, (dur - t) / (dur * 0.45))
    return amp * out * np.clip(env, 0, 1)


def place(buf, sig, at, pan=0.0):
    i = int(at * SR)
    j = min(len(buf), i + len(sig))
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    buf[i:j, 0] += sig[: j - i] * l
    buf[i:j, 1] += sig[: j - i] * r


def space(buf):
    """Light stereo echo for room: two taps, cross-fed."""
    out = buf.copy()
    for delay, g in ((0.11, 0.28), (0.23, 0.16), (0.37, 0.09)):
        d = int(delay * SR)
        out[d:, 0] += g * buf[:-d, 1]
        out[d:, 1] += g * buf[:-d, 0]
    return out


def finish(buf, name):
    buf = space(buf)
    fade = int(0.25 * SR)
    buf[-fade:] *= np.linspace(1, 0, fade)[:, None]
    buf /= np.max(np.abs(buf)) / 0.62                 # peak about -4 dBFS: clear, never harsh
    pcm = (buf * 32767).astype(np.int16)
    os.makedirs(OUT, exist_ok=True)
    wav = os.path.join(OUT, name + ".wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wav, "-c:a", "libvorbis", "-q:a", "5",
                    os.path.join(OUT, name + ".oga")], check=True)
    os.remove(wav)


def startup():
    """Timed to the VELTHON intro (intro.py): the gold line opens on a rising pad, the brackets and the V land on
    bells, the wordmark gets the hook and the full chord, the light sweep shimmers, and it rests before the dive."""
    dur = 6.8
    buf = np.zeros((int(dur * SR), 2))
    place(buf, pad([hz("E3"), hz("B3"), hz("E4")], 4.2, 0.42), 0.0, 0.0)          # 0.0-1.1 gold line opens
    t = np.arange(int(1.2 * SR)) / SR
    rise = 0.10 * np.sin(2 * np.pi * (hz("B5") + 220 * t) * t) * np.minimum(1, t / 1.0) * np.exp(-np.maximum(0, t - 1.0) * 12)
    place(buf, rise, 0.0, 0.2)
    for n, at, p in (("B4", 1.25, -0.4), ("E5", 1.60, 0.4)):                        # 1.2-2.0 brackets rise
        place(buf, bell(hz(n), 1.6, 0.42, bright=0.8), at, p)
    place(buf, bell(hz("B5"), 1.8, 0.48), 2.05, 0.0)                                  # 1.8-2.8 the V
    place(buf, bell(hz("G#6"), 1.4, 0.30, bright=1.3), 2.72, 0.3)                     # gold stroke sparkle
    for n, at, p in (("E5", 3.30, -0.35), ("B5", 3.40, -0.1), ("E6", 3.50, 0.15), ("D#6", 3.64, 0.3),
                     ("B5", 3.72, 0.05), ("G#6", 3.82, 0.25)):                         # 3.3-3.85 VELTHON: the hook
        place(buf, bell(hz(n), 2.2, 0.5), at, p)
    for n, p in (("E4", -0.5), ("G#4", 0.4), ("B4", -0.2), ("E5", 0.5)):              # home chord
        place(buf, bell(hz(n), 2.6, 0.32, bright=0.6), 3.95, p)
    place(buf, pad([hz("E3"), hz("B3"), hz("G#4")], 2.8, 0.38), 3.9, 0.0)
    tb = np.arange(int(2.6 * SR)) / SR
    place(buf, 0.34 * np.sin(2 * np.pi * hz("E2") * tb) * (1 - np.exp(-tb * 40)) * np.exp(-tb * 1.3), 3.95, 0.0)
    for i, n in enumerate(("B6", "E7", "G#6", "B6")):                                 # 3.85-4.8 light sweep
        place(buf, bell(hz(n), 1.0, 0.10, bright=0.5), 4.05 + i * 0.18, -0.6 + i * 0.4)
    finish(buf, "startup")


def shutdown():
    dur = 2.4
    buf = np.zeros((int(dur * SR), 2))
    for n, at, p in (("B5", 0.00, 0.3), ("G#5", 0.17, 0.0), ("E5", 0.34, -0.3), ("B4", 0.55, 0.0)):
        place(buf, bell(hz(n), 1.8, 0.5, bright=0.7), at, p)
    place(buf, pad([hz("E3"), hz("B3")], 2.2, 0.4), 0.0, 0.0)
    finish(buf, "shutdown")


if __name__ == "__main__":
    startup()
    shutdown()
    print("ok", os.listdir(OUT))
