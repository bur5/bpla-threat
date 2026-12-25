#!/usr/bin/env python3
"""Проверка самих проверок: нарочно ломаем мод в копии CI — робот обязан это заметить.

mutants.py break solo|duo   — внести поломки этого сценария в исходники (перед сборкой);
mutants.py verdict solo|duo — после запуска: каждая поломка должна провалить свою проверку, иначе проверка ничего не стоит.
"""
import pathlib
import re
import sys

M = "src/main/java/com/bpla/threat/"
C = "src/client/java/com/bpla/threat/client/"
# сценарий → (что сломано, файл, было, стало, какие проверки обязаны упасть)
MUTANTS = {
    "solo": [
        ("сложность отвечает в чат, но частоту атак и состав облавы не меняет", M + "Difficulty.java",
         "for (String f : FIELDS) {\n                Field field = BplaConfig.class.getField(f);\n                field.set(",
         "for (String f : FIELDS) {\n                if (f.contains(\"Days\") || f.startsWith(\"tcc\")) continue;\n                Field field = BplaConfig.class.getField(f);\n                field.set(",
         ["difficulty_schedule_easy", "difficulty_schedule_hard", "difficulty_raid_easy"]),
        ("размер роя от сложности не зависит", M + "ThreatManager.java",
         "int n = r.nextInt(cfg.bigWaveDronesMin, Math.max(cfg.bigWaveDronesMin, cfg.bigWaveDronesMax) + 1);", "int n = 40;", ["difficulty_big_easy", "difficulty_big_hard"]),
        ("дроны появляются там, где мир стоит на паузе (ошибка, найденная роботом)", M + "ThreatManager.java",
         "if (!level.isPositionEntityTicking(bp)) {", "if (!level.isLoaded(bp)) {", ["drones_fly"]),
        ("атака закрытого мира не забывается (ошибка, найденная роботом)", M + "ThreatManager.java",
         "        bigAlertsLeft = 0;\n        bigNextAlertTick = -1;\n", "", ["world_leftovers"]),
        ("стройка учебки переходит в другой мир (ошибка, найденная роботом)", M + "tcc/CampWorld.java",
         "building = built = false;", "built = false;", ["camp_leftovers"]),
        ("настройки не пишутся в файл", M + "BplaConfig.java",
         "Files.move(tmp, p, java.nio.file.StandardCopyOption.REPLACE_EXISTING);", "", ["settings_saved", "settings_after_restart", "settings_shown_after_restart"]),
        ("неверное число не мешает сохранить", C + "ConfigScreen.java", "save.active = bad.isEmpty();", "save.active = true;", ["settings_bad_value"]),
        ("сирена не доходит до игрока", M + "ThreatManager.java", "sound(p, ModSounds.ALERT_SIREN);", "", ["alarm_player"]),
        ("стрелку к укрытию закрывает чат (было до правки)", M + "ShelterManager.java", "if (since >= BIG_HINT || ", "if (since >= 0 || ", ["alarm_arrow"]),
        ("вместо сообщения мониторинга виден ключ перевода", M + "ThreatManager.java", ": \"bpla.monitor.group\",", ": \"bpla.monitor.grup\",", ["translated"]),
        ("жители не бегут в укрытие", M + "shelter/ShelterEvacuation.java",
         "if (best == null) continue;", "if (best != null || best == null) continue;", ["villagers_run", "drill"]),
        ("взрывы пробивают укрытие", M + "shelter/ShelterBlastShield.java",
         "return near.isEmpty() ? null : new ShelterBlastShield(near);", "return null;", ["blast_shelter"]),
        ("пятая часть воронки не зарастает", M + "Restore.java", "level.setBlock(p, s.state(), 2 | 16);", "if (p.getX() % 5 != 0) level.setBlock(p, s.state(), 2 | 16);", ["craters_restored"]),
        ("стоящих в воронке замуровывает (ошибка, найденная роботом)", M + "Restore.java", "if (free && !makeRoom(level, p, s.state(), map)) continue;", "", ["restore_people"]),
        ("побег ставит на дно мира (ошибка до ревью)", M + "tcc/TccCamp.java", "home.getChunk(bx >> 4, bz >> 4);", "", ["escape_home"]),
    ],
    "duo": [
        ("кнопка сложности на чужом сервере ничего не отправляет", C + "ConfigScreen.java",
         "if (minecraft.player != null) minecraft.player.connection.sendCommand(\"bpla difficulty \" + d.id);", "", ["settings_button_server"]),
        ("учебка строится большими кусками, и землю под неё игра готовит прямо в такте (ошибка, найденная роботом)", M + "tcc/CampWorld.java",
         "        credit = Math.min(SHARE_MAX, credit + ", "        if (building) {\n            step(server, 6);\n            return;\n        }\n        credit = Math.min(SHARE_MAX, credit + ", ["camp_build_smooth"]),
        ("игрока привезли раньше, чем достроена учебка, — остаток строится за один такт", M + "tcc/TccRaids.java",
         "return !r.playersInBus.isEmpty() && CampWorld.isBuilding();", "return false;", ["first_raid"]),
        ("новая учебка ставит картины и манекены поверх старых (ошибка, найденная роботом)", M + "tcc/CampWorld.java",
         "            clearDecor(level, cx, cz);\n", "", ["camp_decor"]),
        ("трава и цветы, сломанные стройкой, остаются на полу (ошибка, найденная роботом)", M + "maidan/MaidanPlacer.java",
         "e -> e instanceof net.minecraft.world.entity.item.ItemEntity && e.tickCount == 0)) e.discard();", "e -> false)) e.discard();", ["camp_clean"]),
        ("названия ракет переводит сервер (ошибка, найденная роботом)", M + "BallisticManager.java",
         "MissileEntity.NAMES[t])).append(\" ×\"", "MissileEntity.NAMES[t]).getString()).append(\" ×\"", ["ballistic_two"]),
        ("Молотов жжёт и защищённый спавн (ошибка до ревью)", M + "item/MolotovEntity.java",
         "if (!mayBuild || thrower != null && !level.mayInteract(thrower, fp)) continue;", "", ["molotov_spawn"]),
        ("музыка только у первого номера", M + "concert/Concert.java",
         "if (p.position().distanceToSqr(s.stage) > range * range) continue;", "if (s.number > 0 || p.position().distanceToSqr(s.stage) > range * range) continue;",
         ["late_hears_next", "concert_to_shelter"]),
        ("опоздавшему ничего не подсказывают", M + "concert/Concert.java",
         "if (s.number + 1 >= s.setlist.size() || alarm(s)) return;", "if (s != null) return;", ["late_hint"]),
        ("сирена не доходит до игроков", M + "ThreatManager.java", "sound(p, ModSounds.ALERT_SIREN);", "", ["alarm_two"]),
        ("вышедший из буса застревает по дороге (ошибка до ревью)", M + "tcc/TccCamp.java",
         "if (!cp.arrivedInCamp && t - cp.arrived > ARRIVE_TIMEOUT) {", "if (cp.arrivedInCamp && t < 0) {", ["left_in_bus"]),
        ("форма затирает броню (ошибка до ревью)", M + "tcc/TccCamp.java",
         "if (p.getItemBySlot(slot).isEmpty()) p.setItemSlot(slot, s);", "p.setItemSlot(slot, s);", ["keep_armor"]),
        ("вещи вышедшего из игры стираются (ошибка до ревью)", M + "tcc/TccCamp.java", "else MISSED.put(cp.id, cp);", "", ["offline_items", "too_late"]),
        ("сложность не пишется в файл", M + "BplaConfig.java",
         "Files.move(tmp, p, java.nio.file.StandardCopyOption.REPLACE_EXISTING);", "", ["crash_difficulty"]),
        ("воронки не попадают в сохранение мира", M + "Restore.java", "if (data != null) data.setDirty();", "", ["crash_crater"]),
        ("данные учебки ждут автосохранения (ошибка, найденная роботом)", M + "tcc/TccStore.java",
         "server.overworld().getDataStorage().scheduleSave();", "", ["crash_locker"]),
    ],
}


def main():
    mode, where = sys.argv[1], sys.argv[2]
    if mode == "break":
        for what, file, old, new, _ in MUTANTS[where]:
            p = pathlib.Path(file)
            s = p.read_text(encoding="utf-8")
            if s.count(old) != 1:
                sys.exit(f"поломка «{what}»: место в {file} найдено {s.count(old)} раз — обнови mutants.py")
            p.write_text(s.replace(old, new), encoding="utf-8")
            print("сломано:", what)
        return
    text = "\n".join(f.read_text(encoding="utf-8") for f in pathlib.Path("robot_out").glob("*_checks.txt"))
    lines, bad = [], 0
    for what, _, _, _, checks in MUTANTS[where]:
        for c in checks:
            m = re.search(rf"^CHECK {c} (OK|FAIL)(.*)$", text, re.M)
            caught = bool(m) and m.group(1) == "FAIL"
            bad += not caught
            lines.append(f"{'ПОЙМАНО  ' if caught else 'ПРОПУЩЕНО'} {what} → {c}: {m.group(2).strip() if m else 'проверка не выполнялась'}")
    report = f"# поломки, {where}: поймано {len(lines) - bad} из {len(lines)}\n" + "\n".join(lines) + "\n"
    pathlib.Path(f"robot_out/mutants_{where}.txt").write_text(report, encoding="utf-8")
    print(report)
    sys.exit(1 if bad or not lines else 0)


main()
