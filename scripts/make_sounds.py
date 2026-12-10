"""Fabrique un son d'ambiance pour chaque événement, sans fichier externe (synthèse pure Python).

    python3 scripts/make_sounds.py          # → sounds/raw/*.wav puis sounds/*.mp3 (via GStreamer)

Chaque son dure 12 s et boucle sans coupure (fondu enchaîné entre la fin et le début).
  mary     : vagues, bois qui grince, cloche du bord
  bermuda  : vent, parasites radio, morse qui s'éteint
  bloop    : le « bloop » (balayage grave qui monte, accéléré comme l'a fait la NOAA), bulles
  titanic  : sous l'eau, sifflet lointain du paquebot, tôle qui gémit
  nemo     : rentrée atmosphérique (double bang + grondement), crépitements, océan vide
  mariana  : bourdon très grave, pings de sonar avec écho, coque sous pression
"""
import math
import random
import shutil
import struct
import subprocess
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "sounds" / "raw", ROOT / "sounds"
SR = 22050
DUR = 12.0
FADE = 1.5          # fondu de bouclage
N = int(SR * DUR)
NF = int(SR * FADE)
TAU = math.tau


# ------------------------------------------------------------------ briques
def buf(n=N + NF):
    return [0.0] * n


def noise(n, seed):
    r = random.Random(seed)
    return [r.uniform(-1, 1) for _ in range(n)]


def lowpass(x, fc):
    a = 1 - math.exp(-TAU * fc / SR)
    y, s = [0.0] * len(x), 0.0
    for i, v in enumerate(x):
        s += a * (v - s)
        y[i] = s
    return y


def lowpass_var(x, fc_fn):
    y, s = [0.0] * len(x), 0.0
    for i, v in enumerate(x):
        a = 1 - math.exp(-TAU * fc_fn(i / SR) / SR)
        s += a * (v - s)
        y[i] = s
    return y


def highpass(x, fc):
    lp = lowpass(x, fc)
    return [a - b for a, b in zip(x, lp)]


def band(x, lo, hi):
    return highpass(lowpass(x, hi), lo)


def add(dst, src, at=0.0, gain=1.0):
    o = int(at * SR)
    for i, v in enumerate(src):
        j = o + i
        if 0 <= j < len(dst):
            dst[j] += v * gain


def tone(dur, freq_fn, partials=((1, 1.0),), env=None, phase=0.0):
    n = int(dur * SR)
    out, ph = [0.0] * n, phase
    for i in range(n):
        t = i / SR
        ph += TAU * freq_fn(t) / SR
        v = sum(a * math.sin(ph * k) for k, a in partials)
        out[i] = v * (env(t) if env else 1.0)
    return out


def bell(f0, dur=4.0, gain=1.0):
    parts = ((1.0, 1.0, 1.2), (2.76, 0.5, 2.2), (5.4, 0.25, 3.5), (8.93, 0.12, 5.0), (0.5, 0.3, 0.8))
    n = int(dur * SR)
    out = [0.0] * n
    for i in range(n):
        t = i / SR
        out[i] = gain * sum(a * math.exp(-t * d) * math.sin(TAU * f0 * r * t) for r, a, d in parts) * min(1, t * 400)
    return out


def creak(dur, f0, f1, seed):
    """Grincement : impulsions irrégulières (stick-slip) filtrées."""
    r = random.Random(seed)
    n = int(dur * SR)
    out, ph = [0.0] * n, 0.0
    for i in range(n):
        t = i / SR
        f = f0 + (f1 - f0) * (t / dur) + r.uniform(-4, 4)
        ph += f / SR
        if ph >= 1:
            ph -= 1
        pulse = (1 - ph) ** 8
        env = math.sin(math.pi * t / dur) ** 2
        out[i] = pulse * env
    return band(out, 180, 1800)


def finish(x, peak=0.89):
    """Bouclage sans coupure + normalisation."""
    y = x[:N]
    for i in range(NF):
        w = i / NF
        y[i] = x[i] * w + x[N + i] * (1 - w)
    m = max(abs(v) for v in y) or 1
    return [v / m * peak for v in y]


def ambient_sea(seed, fc=500, rate=(0.17, 0.11)):
    x = lowpass(noise(N + NF, seed), fc)
    return [v * (0.55 + 0.45 * math.sin(TAU * rate[0] * i / SR) * math.sin(TAU * rate[1] * i / SR + 1)) for i, v in enumerate(x)]


# ------------------------------------------------------------------ sons
def s_mary():
    x = buf()
    sea = ambient_sea(1, 700)
    add(x, sea, gain=3.0)
    add(x, highpass(ambient_sea(2, 3000, (0.23, 0.07)), 900), gain=0.6)   # écume
    for t, f0, f1 in ((1.2, 70, 40), (4.6, 55, 85), (7.9, 60, 35), (10.4, 80, 50)):
        add(x, creak(1.4, f0, f1, int(t * 10)), at=t, gain=0.5)
    add(x, bell(660, 4.0), at=2.6, gain=0.22)
    add(x, bell(660, 4.0), at=3.3, gain=0.16)
    return finish(x)


def s_bermuda():
    x = buf()
    wind = band(noise(N + NF, 3), 250, 1400)
    add(x, [v * (0.4 + 0.6 * (0.5 + 0.5 * math.sin(TAU * 0.09 * i / SR))) for i, v in enumerate(wind)], gain=2.2)
    r = random.Random(4)
    static = highpass(noise(N + NF, 5), 2500)
    gate = [1.0 if r.random() < 0.02 else 0.0 for _ in range(N + NF)]
    g = lowpass(gate, 30)
    add(x, [s * (0.12 + 3.0 * k) for s, k in zip(static, g)], gain=0.35)
    # morse « ... --- ... » qui s'affaiblit, comme une radio qui décroche
    dot, dash, gap = 0.09, 0.27, 0.09
    seq = "...---..."
    t = 2.0
    for rep in range(2):
        for c in seq:
            d = dot if c == "." else dash
            amp = 0.5 * (1 - rep * 0.55) * (0.7 + 0.3 * r.random())
            add(x, tone(d, lambda _t: 720, env=lambda u, d=d: min(1, u * 200, (d - u) * 200)), at=t, gain=amp)
            t += d + gap
        t += 0.6
    return finish(x)


def s_bloop():
    x = buf()
    add(x, ambient_sea(6, 250), gain=2.0)
    # le bloop : un balayage grave qui monte (≈ ×16 pour qu'on l'entende), deux fois
    for at in (1.5, 7.2):
        d = 3.6
        sweep = tone(d, lambda t: 70 + 260 * (t / d) ** 1.6, partials=((1, 1.0), (2, 0.45), (3, 0.2)),
                     env=lambda t: min(1, t * 2.5) * max(0.0, 1 - (t / d) ** 3))
        add(x, lowpass(sweep, 900), at=at, gain=0.9)
    r = random.Random(7)
    for _ in range(26):  # bulles
        f = r.uniform(500, 1400)
        add(x, tone(0.06, lambda t, f=f: f * (1 + 6 * t), env=lambda t: math.sin(math.pi * t / 0.06)), at=r.uniform(0, DUR), gain=0.12)
    return finish(x)


def s_titanic():
    x = buf()
    add(x, ambient_sea(8, 180), gain=2.2)
    # sifflet lointain : accord grave, étouffé par l'eau
    whistle = tone(3.2, lambda t: 110, partials=((1, 1.0), (1.26, 0.8), (1.5, 0.7), (2, 0.3)),
                   env=lambda t: min(1, t * 3) * min(1, (3.2 - t) * 1.5))
    add(x, lowpass(whistle, 400), at=1.0, gain=0.5)
    # tôle qui gémit
    for at, f0 in ((5.4, 48), (8.8, 38)):
        d = 2.6
        g = tone(d, lambda t, f0=f0: f0 + 9 * math.sin(TAU * 0.7 * t) + 6 * t, partials=((1, 1), (2, 0.6), (3, 0.5), (5, 0.3)),
                 env=lambda t, d=d: math.sin(math.pi * t / d) ** 2)
        add(x, lowpass(g, 600), at=at, gain=0.55)
    add(x, creak(1.2, 40, 25, 11), at=10.2, gain=0.4)
    return finish(x)


def s_nemo():
    x = buf()
    add(x, ambient_sea(9, 400, (0.05, 0.13)), gain=1.6)
    # double bang supersonique
    for at in (1.0, 1.22):
        b = lowpass(noise(int(0.5 * SR), int(at * 100)), 160)
        add(x, [v * math.exp(-i / SR * 10) for i, v in enumerate(b)], at=at, gain=5.0)
    # grondement de rentrée qui s'éloigne
    roar = lowpass_var(noise(int(6 * SR), 12), lambda t: 900 * math.exp(-t / 1.8) + 60)
    add(x, [v * min(1, t * 3) * math.exp(-t / 2.4) for v, t in ((v, i / SR) for i, v in enumerate(roar))], at=1.3, gain=2.4)
    r = random.Random(13)
    for _ in range(70):  # crépitements
        c = highpass(noise(int(0.012 * SR), r.randint(0, 10 ** 6)), 1500)
        add(x, c, at=1.4 + r.expovariate(0.6), gain=r.uniform(0.05, 0.25))
    return finish(x)


def s_mariana():
    x = buf()
    drone = tone(DUR + FADE, lambda t: 55, partials=((1, 1.0), (1.5, 0.35), (2.01, 0.25)))
    add(x, [v * (0.7 + 0.3 * math.sin(TAU * 0.08 * i / SR)) for i, v in enumerate(drone)], gain=0.45)
    add(x, lowpass(noise(N + NF, 14), 120), gain=1.4)
    for at in (1.0, 5.0, 9.0):  # ping + écho
        for k, g in enumerate((1.0, 0.35, 0.12)):
            add(x, tone(1.6, lambda t: 1480, partials=((1, 1), (2, 0.1)), env=lambda t: min(1, t * 300) * math.exp(-t * 4)),
                at=at + k * 0.55, gain=0.22 * g)
    add(x, creak(1.6, 30, 22, 15), at=3.0, gain=0.6)
    add(x, creak(1.2, 36, 28, 16), at=7.4, gain=0.45)
    return finish(x)


SOUNDS = {"mary": s_mary, "bermuda": s_bermuda, "bloop": s_bloop, "titanic": s_titanic, "nemo": s_nemo, "mariana": s_mariana}


def write_wav(path, samples):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, v)) * 32767)) for v in samples))


def to_mp3(src, dst):
    gst = shutil.which("gst-launch-1.0")
    if not gst:
        print("  (GStreamer absent : seul le WAV est créé)")
        return
    subprocess.run([gst, "-q", "filesrc", f"location={src}", "!", "wavparse", "!", "audioconvert", "!", "audioresample", "!",
                    "lamemp3enc", "target=bitrate", "bitrate=96", "cbr=true", "!", "filesink", f"location={dst}"], check=True)


if __name__ == "__main__":
    import sys
    RAW.mkdir(parents=True, exist_ok=True)
    only = sys.argv[1:]
    for key, fn in SOUNDS.items():
        if only and key not in only:
            continue
        wav = RAW / f"{key}.wav"
        write_wav(wav, fn())
        mp3 = OUT / f"sound_{key}.mp3"
        to_mp3(wav, mp3)
        print(f"{mp3.name:20s} {mp3.stat().st_size // 1024 if mp3.exists() else 0:4d} Ko")
