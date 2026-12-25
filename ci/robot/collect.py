#!/usr/bin/env python3
"""Сбор итогов робота: ошибки в логах, снимки в JPEG (их читают через ветку ci-shots), сводка проверок.

collect.py ИМЯ папка_клиента… — складывает всё в robot_out/, код выхода 1, если есть проваленная проверка.
"""
import os
import pathlib
import re
import sys

from PIL import Image

name, dirs = sys.argv[1], [pathlib.Path(d) for d in sys.argv[2:]]
out = pathlib.Path("robot_out")
out.mkdir(exist_ok=True)

# Ошибки, которые даёт сама машина CI (нет звуковой карты, нет входа в Microsoft, программная видеокарта), а не мод
NOISE = re.compile(r"SoundSystem|OpenAL|flite|[Nn]arrat|[Rr]ealms|authlib|profile key|Failed to (?:fetch|retrieve) |GLX|OpenGL|post effect|401|"
                   r"Class path entries reference missing|Anisotropic|gametests failed|Minecraft has crashed|broken icon|"
                   r"Negative index in crash report handler|POI data mismatch: never registered|"
                   r"неизвестный блок minecraft:(?:polished_andesite_wall|black_stained_iron_bars)")     # эти два — известная мелочь из ревью
BAD = re.compile(r"/(?:ERROR|FATAL)\]|WARN\].*bpla|(?:[Mm]issing|[Uu]nable|[Ff]ailed|does not exist).*bpla|Exception in server tick loop|This crash report")
problems = {}
for log in sorted(out.glob("*.log")):
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        if BAD.search(line) and not NOISE.search(line) and "[robot]" not in line and ">>>" not in line:
            key = log.name + ": " + re.sub(r"^\[[\d:]+\] ", "", line)[:260]
            problems[key] = problems.get(key, 0) + 1
lines = [f"CHECK log_{name} {'FAIL' if problems else 'OK'} неожиданных ошибок в логах {len(problems)}"]
lines += [f"    {n}× {k}" for k, n in list(problems.items())[:25]]
(out / f"log_{name}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

for d in dirs:
    checks = d / "robot_checks.txt"
    if checks.exists():
        (out / f"{d.name}_checks.txt").write_text(checks.read_text(encoding="utf-8"), encoding="utf-8")
    events = d / "robot_events.tsv"
    if events.exists():
        (out / f"{d.name}_events.tsv").write_text(events.read_text(encoding="utf-8"), encoding="utf-8")
    for png in sorted(d.glob("screenshots/*.png")):
        Image.open(png).convert("RGB").save(out / f"{d.name}_{png.stem}.jpg", quality=88)

checks = [l for f in sorted(out.glob("*_checks.txt")) + [out / f"log_{name}.txt"] for l in f.read_text(encoding="utf-8").splitlines()]
good = sum(1 for l in checks if re.match(r"CHECK \S+ OK", l))
bad = [l for l in checks if re.match(r"CHECK \S+ FAIL", l)]
report = f"# {name}: пройдено {good}, провалено {len(bad)}\n" + "\n".join(checks) + "\n"
(out / f"summary_{name}.txt").write_text(report, encoding="utf-8")
print(report)
if os.environ.get("GITHUB_STEP_SUMMARY"):
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
        f.write("```\n" + report + "```\n")
sys.exit(1 if bad or not good else 0)
