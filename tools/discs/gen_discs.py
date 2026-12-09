"""Пластинки BPLA Threat: из tools/discs/tracks.json (+ файлы mp3/wav/ogg в tools/discs/audio) собирает всё, что нужно моду:
  sounds/music/disc_N.ogg, записи в sounds.json, jukebox_song/disc_N.json, модели и текстуры предметов, строки перевода,
  и список пластинок assets/bpla_threat/discs.txt, по которому Java регистрирует предметы.
Если трек без файла — синтезируется мелодия-заглушка (собственная, в народном ладу), чтобы всё работало до прихода музыки.

tracks.json: [{"file": "song.mp3" | null, "title": "Назва", "author": "Виконавець"}, ...]
Запуск: python3 tools/discs/gen_discs.py"""
import json, math, os, random, subprocess, wave
import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
RES = os.path.join(ROOT, "src/main/resources")
A = os.path.join(RES, "assets/bpla_threat")
D = os.path.join(RES, "data/bpla_threat")
HERE = os.path.dirname(os.path.abspath(__file__))
SR = 22050

# цвета этикеток: «ванильные» пластинки отличаются цветом центра
COLORS = [(229, 196, 40), (58, 98, 200), (196, 52, 46), (70, 160, 70), (150, 70, 190), (236, 120, 40), (40, 170, 180),
          (230, 230, 230), (230, 110, 160), (110, 80, 50), (150, 200, 60), (90, 90, 100), (250, 220, 120), (30, 60, 120), (160, 30, 70)]


def disc_texture(i, path):
    """16×16 в стиле ванильных пластинок: чёрный диск, дорожки, блик, цветная этикетка, отверстие."""
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    px = img.load()
    c = COLORS[i % len(COLORS)]
    for y in range(16):
        for x in range(16):
            dx, dy = x - 7.5, y - 7.5
            r = math.hypot(dx, dy)
            if r > 7.6: continue
            if r > 6.7: col = (18, 18, 20)                                  # кромка
            elif r > 3.2:
                groove = int(r * 2) % 2
                col = (40, 40, 44) if groove else (30, 30, 33)
                if -dx - dy > 4.5 and r > 4.5: col = (74, 74, 80)           # блик сверху-слева
            elif r > 1.1:
                k = 1.0 if dx + dy < 0 else 0.8
                col = tuple(int(v * k) for v in c)
            else:
                col = (12, 12, 14)                                          # отверстие
            px[x, y] = col + (255,)
    img.save(path)


# ---------- синтез заглушек ----------
MODES = {"minor": [0, 2, 3, 5, 7, 8, 10], "harm": [0, 2, 3, 5, 7, 8, 11], "dorian": [0, 2, 3, 5, 7, 9, 10], "major": [0, 2, 4, 5, 7, 9, 11]}


def tone(freq, dur, kind):
    t = np.arange(int(SR * dur)) / SR
    if kind == "pluck":       # бандура/гитара: быстрая атака, экспоненциальный спад
        env = np.exp(-t * 3.2)
        w = sum(np.sin(2 * np.pi * freq * k * t) / k ** 1.4 for k in range(1, 6))
    elif kind == "flute":     # сопилка: мягкая атака, лёгкое вибрато
        env = np.minimum(1, t * 18) * np.exp(-t * 0.6)
        vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t)
        w = np.sin(2 * np.pi * freq * vib * t) + 0.12 * np.sin(4 * np.pi * freq * t)
    else:                     # «фортепиано»
        env = np.minimum(1, t * 60) * np.exp(-t * 2.0)
        w = np.sin(2 * np.pi * freq * t) + 0.4 * np.sin(4 * np.pi * freq * t) + 0.15 * np.sin(6 * np.pi * freq * t)
    return w * env


def _add(out, a, s):
    a = max(0, a)
    n = min(len(s), len(out) - a)
    if n > 0: out[a:a + n] += s[:n]


def melody(seed, seconds=48):
    """Собственная мелодия-заглушка: фразы по 8 долей, ответ-вопрос, бас на тонике/доминанте."""
    rnd = random.Random(seed)
    mode = MODES[rnd.choice(list(MODES))]
    root = 57 + rnd.randint(-3, 5)
    bpm = rnd.choice([84, 96, 108, 120])
    beat = 60 / bpm
    kind = rnd.choice(["pluck", "flute", "piano"])
    out = np.zeros(int(SR * (seconds + 2)))
    t = 0.0
    phrase = []
    deg = 0
    for _ in range(8):
        deg = max(-2, min(9, deg + rnd.choice([-2, -1, -1, 0, 1, 1, 2, 3])))
        phrase.append((deg, rnd.choice([0.5, 0.5, 1, 1, 1.5, 2])))
    bar = 0
    while t < seconds:
        ph = phrase if bar % 4 != 3 else [(d + (2 if i < 4 else 0), l) for i, (d, l) in enumerate(phrase)]
        for i, (d, l) in enumerate(ph):
            if bar % 2 == 1 and i == len(ph) - 1: d = 0                # ответная фраза заканчивается на тонике
            octv, st = divmod(d, 7)
            note = root + 12 * octv + mode[st]
            f = 440 * 2 ** ((note - 69) / 12)
            s = tone(f, l * beat * 1.6, kind) * 0.32
            _add(out, int(t * SR), s)
            t += l * beat
        b = tone(440 * 2 ** ((root - 24 - 69) / 12), 4 * beat, "pluck") * 0.25
        _add(out, int((t - 4 * beat) * SR), b)
        bar += 1
    out = out[:int(SR * seconds)]
    fade = np.minimum(1, np.minimum(np.arange(len(out)) / SR / 0.5, (len(out) - np.arange(len(out))) / SR / 2.0))
    out = out * fade
    return out / max(1e-6, np.abs(out).max()) * 0.8


def write_ogg(samples, path):
    wav = path + ".wav"
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((samples * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-ac", "1", "-ar", str(SR), "-c:a", "libvorbis", "-q:a", "2", path], check=True)
    os.remove(wav)


def convert(src, path):
    """Чужой файл → моно ogg (позиционный звук в проигрывателе должен быть моно)."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-ac", "1", "-ar", "44100", "-c:a", "libvorbis", "-q:a", "4", path], check=True)


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True)
    return float(r.stdout.strip())


def main():
    tracks = json.load(open(os.path.join(HERE, "tracks.json")))
    os.makedirs(os.path.join(A, "sounds/music"), exist_ok=True)
    os.makedirs(os.path.join(D, "jukebox_song"), exist_ok=True)
    os.makedirs(os.path.join(A, "textures/item"), exist_ok=True)
    os.makedirs(os.path.join(A, "models/item"), exist_ok=True)
    os.makedirs(os.path.join(A, "items"), exist_ok=True)
    # убрать старые пластинки (если их стало меньше)
    for folder, pre in ((os.path.join(A, "sounds/music"), "disc_"), (os.path.join(D, "jukebox_song"), "disc_"),
                        (os.path.join(A, "textures/item"), "music_disc_"), (os.path.join(A, "models/item"), "music_disc_"), (os.path.join(A, "items"), "music_disc_")):
        for f in os.listdir(folder):
            if f.startswith(pre): os.remove(os.path.join(folder, f))
    sounds = json.load(open(os.path.join(A, "sounds.json")))
    for k in [k for k in sounds if k.startswith("music.disc_")]: sounds.pop(k)
    langs = {f: json.load(open(os.path.join(A, "lang", f))) for f in os.listdir(os.path.join(A, "lang"))}
    for L in langs.values():
        for k in [k for k in L if "music_disc_" in k or "jukebox_song.bpla_threat" in k]: L.pop(k)
    ids = []
    for i, tr in enumerate(tracks, 1):
        name = f"disc_{i}"
        ogg = os.path.join(A, "sounds/music", name + ".ogg")
        if tr.get("file"):
            convert(os.path.join(HERE, "audio", tr["file"]), ogg)
        else:
            write_ogg(melody(1000 + i), ogg)
        secs = duration(ogg)
        sounds[f"music.{name}"] = {"sounds": [{"name": f"bpla_threat:music/{name}", "stream": True}]}
        json.dump({"sound_event": f"bpla_threat:music.{name}",
                   "description": {"translate": f"jukebox_song.bpla_threat.{name}"},
                   "length_in_seconds": round(secs, 1), "comparator_output": (i - 1) % 15 + 1},
                  open(os.path.join(D, "jukebox_song", name + ".json"), "w"), ensure_ascii=False, indent=2)
        disc_texture(i - 1, os.path.join(A, "textures/item", f"music_disc_{i}.png"))
        json.dump({"parent": "minecraft:item/generated", "textures": {"layer0": f"bpla_threat:item/music_disc_{i}"}},
                  open(os.path.join(A, "models/item", f"music_disc_{i}.json"), "w"), indent=2)
        json.dump({"model": {"type": "minecraft:model", "model": f"bpla_threat:item/music_disc_{i}"}},
                  open(os.path.join(A, "items", f"music_disc_{i}.json"), "w"), indent=2)
        desc = f"{tr['author']} — {tr['title']}" if tr.get("author") else tr["title"]
        for f, L in langs.items():
            L[f"item.bpla_threat.music_disc_{i}"] = {"ru_ru.json": "Пластинка", "uk_ua.json": "Платівка"}.get(f, "Music Disc")
            L[f"jukebox_song.bpla_threat.{name}"] = desc
        ids.append(f"music_disc_{i}")
    json.dump(sounds, open(os.path.join(A, "sounds.json"), "w"), ensure_ascii=False, indent=2)
    for f, L in langs.items(): json.dump(L, open(os.path.join(A, "lang", f), "w"), ensure_ascii=False, indent=2)
    open(os.path.join(A, "discs.txt"), "w").write("\n".join(ids) + "\n")
    os.makedirs(os.path.join(D, "tags/item"), exist_ok=True)
    json.dump({"values": [f"bpla_threat:{i}" for i in ids]}, open(os.path.join(D, "tags/item/music_discs.json"), "w"), indent=2)
    print("discs:", len(ids))


if __name__ == "__main__":
    main()
