"""Музыка концертов: из tools/concert/tracks.json (+ свои mp3/wav/ogg в tools/concert/audio) собирает
sounds/music/concert_N.ogg, записи concert.track_N в sounds.json и список assets/bpla_threat/concerts.txt
(«номер секунды bpm название») — по нему мод регистрирует звуки и знает длину номера.
Трек без файла — синтезируется заглушка: собственная танцевальная мелодия 120 BPM (бочка, хлопки, хэт, бас, синт).
Танцы подтанцовки идут в такт bpm из tracks.json (для своих треков укажи их темп).
Запуск: python3 tools/concert/gen_concert.py"""
import json, os, random, subprocess, sys, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../.."))
A = os.path.join(ROOT, "src/main/resources/assets/bpla_threat")
SR = 22050


def env(n, a=0.005, d=0.2):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / d)


def kick():
    n = int(SR * 0.35)
    t = np.arange(n) / SR
    f = 50 + 90 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 0.12)


def clap(rnd):
    n = int(SR * 0.18)
    return np.array([rnd.uniform(-1, 1) for _ in range(n)]) * env(n, 0.002, 0.05) * 0.6


def hat(rnd):
    n = int(SR * 0.05)
    x = np.array([rnd.uniform(-1, 1) for _ in range(n)])
    x = np.diff(np.concatenate([[0], x]))                     # грубый ВЧ-фильтр
    return x * env(n, 0.001, 0.015) * 0.35


def synth(freq, dur, kind="saw"):
    n = int(SR * dur)
    t = np.arange(n) / SR
    if kind == "saw":
        w = sum(np.sin(2 * np.pi * freq * k * t) / k for k in range(1, 8)) * 0.6
        e = env(n, 0.01, dur * 0.7)
    elif kind == "bass":
        w = np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(4 * np.pi * freq * t)
        e = env(n, 0.005, dur * 0.8)
    else:                                                      # «пад» для аккордов
        w = sum(np.sin(2 * np.pi * freq * k * t + k) / (k * k) for k in range(1, 5))
        e = np.minimum(1, t / 0.05) * np.exp(-t / (dur * 0.9))
    return w * e


def add(out, at, s, g=1.0):
    a = int(at * SR)
    n = min(len(s), len(out) - a)
    if n > 0: out[a:a + n] += s[:n] * g


def placeholder(seed, seconds=72, bpm=120):
    rnd = random.Random(seed)
    beat = 60 / bpm
    out = np.zeros(int(SR * (seconds + 1)))
    root = 45 + rnd.randint(0, 5)                              # A2..D3
    minor = rnd.random() < 0.6
    scale = [0, 2, 3, 5, 7, 8, 10] if minor else [0, 2, 4, 5, 7, 9, 11]
    prog = [0, 5, 3, 4] if minor else [0, 4, 5, 3]             # i–VI–iv–v / I–V–vi–IV
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    # собственная фраза на 8 долей (с вариацией на 4-м такте)
    phrase = [rnd.choice([0, 2, 4, 4, 5, 7, 7, 9]) for _ in range(8)]
    rhythm = [rnd.choice([0.5, 0.5, 1.0]) for _ in range(8)]
    k, cl, ht = kick(), clap(rnd), hat(rnd)
    t, bar = 0.0, 0
    while t < seconds:
        chord = prog[bar % 4]
        intro = bar < 2
        for b in range(4):
            tb = t + b * beat
            add(out, tb, k, 0.9 if not intro or b % 2 == 0 else 0.5)
            if b % 2 == 1 and not intro: add(out, tb, cl, 0.8)
            add(out, tb + beat / 2, ht, 0.9)
            add(out, tb, ht, 0.5)
            note = root + scale[chord % 7] + (12 if b % 2 else 0)
            add(out, tb + beat / 2, synth(hz(note), beat * 0.45, "bass"), 0.45)          # бас на «и»
        for deg in (0, 2, 4):                                                               # аккорд-пад на такт
            m = root + 24 + scale[(chord + deg) % 7] + 12 * ((chord + deg) // 7)
            add(out, t, synth(hz(m), beat * 4, "pad"), 0.12)
        if not intro and bar % 8 not in (6, 7):                                             # мелодия (кроме брейка)
            tt = t
            for i in range(8):
                d = phrase[i] + (2 if bar % 4 == 3 and i > 4 else 0)
                m = root + 24 + scale[d % 7] + 12 * (d // 7)
                add(out, tt, synth(hz(m), rhythm[i] * beat * 0.9, "saw"), 0.16)
                tt += rhythm[i] * beat
                if tt >= t + 4 * beat: break
        t += 4 * beat
        bar += 1
    out = out[:int(SR * seconds)]
    fade = np.minimum(1, np.minimum(np.arange(len(out)) / SR / 0.3, (len(out) - np.arange(len(out))) / SR / 3.0))
    out = np.tanh(out * fade * 1.4)
    return out / max(1e-6, np.abs(out).max()) * 0.85


def write_ogg(samples, path):
    wav = path + ".wav"
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((samples * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-ac", "1", "-ar", str(SR), "-c:a", "libvorbis", "-q:a", "2", path], check=True)
    os.remove(wav)


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True)
    return float(r.stdout.strip())


def main():
    tracks = json.load(open(os.path.join(HERE, "tracks.json")))
    mus = os.path.join(A, "sounds/music")
    os.makedirs(mus, exist_ok=True)
    for f in os.listdir(mus):
        if f.startswith("concert_"): os.remove(os.path.join(mus, f))
    sounds = json.load(open(os.path.join(A, "sounds.json")))
    for k in [k for k in sounds if k.startswith("concert.track_")]: sounds.pop(k)
    lines = []
    for i, tr in enumerate(tracks, 1):
        out = os.path.join(mus, f"concert_{i}.ogg")
        if tr.get("file"):
            src = os.path.join(HERE, "audio", tr["file"])
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-ac", "1", "-ar", "44100", "-c:a", "libvorbis", "-q:a", "4", out], check=True)
        else:
            write_ogg(placeholder(100 + i), out)
        sec = duration(out)
        sounds[f"concert.track_{i}"] = {"sounds": [{"name": f"bpla_threat:music/concert_{i}", "stream": True}]}
        lines.append(f"{i} {sec:.1f} {int(tr.get('bpm', 120))} {tr.get('title', '')}")
        print(f"concert_{i}: {sec:.1f} s")
    json.dump(sounds, open(os.path.join(A, "sounds.json"), "w"), ensure_ascii=False, indent=2)
    open(os.path.join(A, "concerts.txt"), "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
