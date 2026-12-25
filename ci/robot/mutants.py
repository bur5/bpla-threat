#!/usr/bin/env python3
"""Проверка самих проверок: нарочно ломаем мод в копии CI — робот обязан это заметить.

mutants.py break          — внести поломки в исходники (перед сборкой);
mutants.py verdict solo|duo — после запуска: каждая поломка должна провалить свою проверку, иначе проверка ничего не стоит.
"""
import pathlib
import re
import sys

M = "src/main/java/com/bpla/threat/"
# (сценарий, что сломано, файл, было, стало, какие проверки обязаны упасть)
MUTANTS = [
    ("solo", "сложность только отвечает в чат, но чисел не меняет", M + "Difficulty.java",
     "for (String f : FIELDS) {\n                Field field = BplaConfig.class.getField(f);\n                field.set(",
     "for (String f : List.of(\"ballisticPerHour\")) {\n                Field field = BplaConfig.class.getField(f);\n                field.set(",
     ["difficulty_schedule_easy", "difficulty_schedule_hard", "difficulty_order", "difficulty_big_hard", "difficulty_raid_hard"]),
    ("solo", "настройки не пишутся в файл", M + "BplaConfig.java",
     "Files.move(tmp, p, java.nio.file.StandardCopyOption.REPLACE_EXISTING);", "", ["settings_saved", "settings_after_restart", "settings_shown_after_restart"]),
    ("solo", "неверное число не мешает сохранить", "src/client/java/com/bpla/threat/client/ConfigScreen.java",
     "save.active = bad.isEmpty();", "save.active = true;", ["settings_bad_value"]),
    ("solo", "взрывы пробивают укрытие", M + "shelter/ShelterBlastShield.java",
     "return near.isEmpty() ? null : new ShelterBlastShield(near);", "return null;", ["blast_shelter"]),
    ("solo", "жители не бегут в укрытие", M + "shelter/ShelterEvacuation.java",
     "if (best == null) continue;", "if (best != null || best == null) continue;", ["villagers_run", "drill"]),
    ("solo", "сирена и надпись не доходят до игрока", M + "ThreatManager.java",
     "sound(p, ModSounds.ALERT_SIREN);", "", ["alarm_player"]),
    ("solo", "побег ставит на дно мира (ошибка до ревью)", M + "tcc/TccCamp.java",
     "home.getChunk(bx >> 4, bz >> 4);", "", ["escape_home"]),
    ("duo", "музыка только у первого номера", M + "concert/Concert.java",
     "if (p.position().distanceToSqr(s.stage) > range * range) continue;", "if (s.number > 0 || p.position().distanceToSqr(s.stage) > range * range) continue;",
     ["late_hears_next", "concert_to_shelter"]),
    ("duo", "опоздавшему ничего не подсказывают", M + "concert/Concert.java",
     "if (s.number + 1 >= s.setlist.size() || alarm(s)) return;", "if (s != null) return;", ["late_hint"]),
    ("duo", "вещи вышедшего из игры стираются (ошибка до ревью)", M + "tcc/TccCamp.java",
     "else MISSED.put(cp.id, cp);", "", ["offline_items"]),
    ("duo", "данные учебки ждут автосохранения (ошибка, найденная роботом)", M + "tcc/TccStore.java",
     "server.overworld().getDataStorage().scheduleSave();", "", ["crash_locker"]),
    ("solo", "атака закрытого мира не забывается (ошибка, найденная роботом)", M + "ThreatManager.java",
     "        bigAlertsLeft = 0;\n        bigNextAlertTick = -1;\n", "", ["world_leftovers"]),
    ("solo", "дроны появляются там, где мир стоит на паузе (ошибка, найденная роботом)", M + "ThreatManager.java",
     "if (!level.isPositionEntityTicking(bp)) {", "if (!level.isLoaded(bp)) {", ["difficulty_felt"]),
    ("duo", "воронки не попадают в сохранение мира", M + "Restore.java",
     "if (data != null) data.setDirty();", "", ["crash_crater"]),
]


def main():
    if sys.argv[1] == "break":
        for _, what, file, old, new, _ in MUTANTS:
            p = pathlib.Path(file)
            s = p.read_text(encoding="utf-8")
            if s.count(old) != 1:
                sys.exit(f"поломка «{what}»: место в {file} найдено {s.count(old)} раз — обнови mutants.py")
            p.write_text(s.replace(old, new), encoding="utf-8")
            print("сломано:", what)
        return
    text = "\n".join(f.read_text(encoding="utf-8") for f in pathlib.Path("robot_out").glob("*_checks.txt"))
    lines, bad = [], 0
    for where, what, _, _, _, checks in MUTANTS:
        if where != sys.argv[2]:
            continue
        for c in checks:
            m = re.search(rf"^CHECK {c} (OK|FAIL)(.*)$", text, re.M)
            caught = bool(m) and m.group(1) == "FAIL"
            bad += not caught
            lines.append(f"{'ПОЙМАНО ' if caught else 'ПРОПУЩЕНО'} {what} → {c}: {m.group(2).strip() if m else 'проверка не выполнялась'}")
    report = f"# поломки, {sys.argv[2]}: поймано {len(lines) - bad} из {len(lines)}\n" + "\n".join(lines) + "\n"
    pathlib.Path(f"robot_out/mutants_{sys.argv[2]}.txt").write_text(report, encoding="utf-8")
    print(report)
    sys.exit(1 if bad or not lines else 0)


main()
