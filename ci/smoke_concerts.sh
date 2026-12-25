#!/usr/bin/env bash
# Сложность (T-minecraft-2), сет-лист (T-minecraft-4) и концерт в укрытии (T-minecraft-6): та же деревня, что в smoke_shelters.sh.
# Пресеты командой и после перезапуска; два номера подряд и бис; тревога посреди номера и в первые секунды; укрытия рядом нет;
# зрителей нет; падение сервера посреди ночного концерта. Итог — в server7.log и server8.log, маркеры *_OK / *_FAIL — в конце.
set -u
mkdir -p run/config
CFG=run/config/bpla_threat.json
echo "eula=true" > run/eula.txt
echo '{"debug": true, "randomEnabled": false, "ballisticRandom": false, "tccEnabled": false, "concertSongsMin": 2, "concertSongsMax": 2, "concertEncoreAudience": 4}' > $CFG
printf 'online-mode=false\nlevel-name=world_concerts\nlevel-seed=bpla-shelters\nlevel-type=minecraft\\:normal\nspawn-protection=0\npause-when-empty-seconds=0\nmax-tick-time=-1\n' > run/server.properties
launch(){ # $1 — лог
  LOG="$1"; rm -f /tmp/srvin7; mkfifo /tmp/srvin7
  (timeout 1200 ./gradlew runServer --console=plain < /tmp/srvin7 > "$LOG" 2>&1; echo "EXIT $?" >> "$LOG") &
  exec 7>/tmp/srvin7
  for i in $(seq 1 150); do grep -q "Done (" "$LOG" && break; grep -q "^EXIT" "$LOG" && break; sleep 3; done
}
send(){ echo "$1" >&7; echo ">>> $1" >> "$LOG"; sleep "${2:-2}"; }
MARK=0
mark(){ MARK=$(wc -l < "$LOG"); }                                   # дальше смотрим только новые строки лога
seen(){ tail -n +"$((MARK + 1))" "$LOG" | grep -v ">>>" | grep -qE "$1"; }
waitfor(){ for i in $(seq 1 "$2"); do seen "$1" && return 0; sleep 1; done; return 1; }
RESULT=""
check(){ if seen "$2"; then RESULT+="$1_OK"$'\n'; else RESULT+="$1_FAIL (нет в логе: $2)"$'\n'; fi; }
infile(){ if grep -q "$2" $CFG; then RESULT+="$1_OK"$'\n'; else RESULT+="$1_FAIL (нет в конфиге: $2)"$'\n'; fi; }

launch server7.log
# --- сложность ---
mark; send "bpla difficulty" 1;                      check DIFFICULTY_DEFAULT "DIFFICULTY normal small=2.0-5.0 .*raid=0.35 quota=3-4 concert=0.5"
mark; send "bpla difficulty hard" 1;                 check DIFFICULTY_HARD "DIFFICULTY SET hard small=1.0-2.5 big=5.0-10.0 ballistic=0.4 raid=0.6 quota=4-6 concert=0.3"
infile DIFFICULTY_HARD_SAVED '"difficulty": "hard"'; infile DIFFICULTY_HARD_FIELDS '"tccQuotaMax": 6'
infile DIFFICULTY_KEEPS_OTHERS '"concertSongsMax": 2'
mark; send "bpla difficulty easy" 1;                 check DIFFICULTY_EASY "DIFFICULTY SET easy small=4.0-8.0 .*raid=0.15 quota=1-2 concert=0.75"
sed -i 's/"tccQuotaMax": 2/"tccQuotaMax": 3/' $CFG
mark; send "bpla reload" 1; send "bpla difficulty" 1; check DIFFICULTY_CUSTOM "DIFFICULTY custom .*quota=1-3"
mark; send "bpla difficulty impossible" 1;           check DIFFICULTY_UNKNOWN "Incorrect argument"
echo '{"difficulty": "easy", oops' > $CFG                                    # опечатка в JSON: старый файл не пропадает
mark; send "bpla reload" 1; send "bpla difficulty hard" 1; infile DIFFICULTY_AFTER_BROKEN '"difficulty": "hard"'
grep -q oops run/config/bpla_threat.json.broken && RESULT+="CONFIG_BROKEN_KEPT_OK"$'\n' || RESULT+="CONFIG_BROKEN_KEPT_FAIL"$'\n'

# --- деревня и укрытия ---
S="execute positioned -457 64 -5"
send "forceload add -560 -110 -350 100" 12
send "time set 5000" 1
send "$S run bpla shelter village" 12
send "$S run bpla shelter status" 1
STAGE="execute positioned -457 64 12 positioned over motion_blocking_no_leaves"

# --- сет-лист: два номера целиком, потом бис (в деревне больше четырёх жителей) ---
mark; send "$STAGE run bpla concert stage" 30
send "bpla concert status" 1; send "bpla perf concert_show" 1
waitfor "\[CONCERT\] number 2/2 starts" 90;          check CONCERT_SECOND_SONG "\[CONCERT\] number 2/2 starts"
waitfor "\[CONCERT\] finished" 220
check CONCERT_ENCORE "\[CONCERT\] number 3/3 \(encore\) starts"; check CONCERT_FULL_SET "\[CONCERT\] finished: bowed"

# --- тревога посреди номера: настоящая сирена, номер допет в убежище ---
mark; send "$STAGE run bpla concert stage" 25
send "bpla start small" 8
send "bpla concert status" 1; send "$S run bpla shelter status" 1
waitfor "starts in shelter" 70;                      check SHELTER_CONCERT "\[CONCERT\] number 1/2 starts in shelter big"
send "$S run bpla shelter status" 1; send "bpla perf concert_in_shelter" 1; send "bpla concert status" 1
waitfor "\[CONCERT\] finished" 420;                  check SHELTER_CONCERT_SUNG "\[CONCERT\] number 1/2 finished in shelter, spectators [1-9]"
check SHELTER_CONCERT_END "\[CONCERT\] finished: bowed"; check SHELTER_AUDIENCE "everyone is in the shelter after [0-9]+ s: [1-9]"
send "bpla stop" 1

# --- тревога в первую секунду концерта (учебная) ---
mark; send "$STAGE run bpla concert stage" 1
send "$S run bpla shelter drill 25" 1
waitfor "starts in shelter" 70;                      check EARLY_ALARM "not started: moving to shelter"
check EARLY_ALARM_SUNG "\[CONCERT\] number 1/2 starts in shelter"
send "bpla concert next" 1; waitfor "\[CONCERT\] finished" 200; check EARLY_ALARM_END "\[CONCERT\] finished"

# --- гастрольный фургон: из убежища артисты поднимаются к нему и уезжают ---
mark; send "$STAGE run bpla concert van" 5
waitfor "number 1/2 starts" 90; sleep 5; send "$S run bpla shelter drill 20" 1
waitfor "starts in shelter" 70;                      check VAN_SHELTER "\[CONCERT\] number 1/2 starts in shelter"
send "bpla concert next" 1; waitfor "\[CONCERT\] finished" 200
check VAN_LEAVES "\[CONCERT\] van leaving";          check VAN_GONE "\[CONCERT\] finished: left"

# --- выключатель: концерт поёт под сирену, как раньше ---
sed -i 's/"concertShelterEnabled": true/"concertShelterEnabled": false/' $CFG; send "bpla reload" 1
mark; send "$STAGE run bpla concert stage" 8
send "$S run bpla shelter drill 10" 5; send "bpla concert status" 1; check SHELTER_CONCERT_OFF "CONCERT_STATUS .*фаза SHOW"
send "bpla concert stop" 1
sed -i 's/"concertShelterEnabled": false/"concertShelterEnabled": true/' $CFG; send "bpla reload" 1

# --- укрытия рядом нет, зрителей нет: пауза до отбоя, номер заново, для пустого поля второй не поют ---
send "forceload add 200 200 260 260" 8
send "fill 218 99 218 256 99 242 minecraft:stone" 1                    # ровная площадка в воздухе: внизу здесь море
FAR="execute positioned 230 100 230"
mark; send "$FAR run bpla concert stage" 8
send "$FAR run bpla shelter drill 8" 12;             check NO_SHELTER_PAUSE "no shelter within 64 blocks, waiting for the all-clear"
waitfor "starts again" 30;                           check NO_SHELTER_RESUME "all clear, number 1/2 starts again"
waitfor "number 1/2 starts" 20; sleep 3; send "bpla concert next" 1
waitfor "\[CONCERT\] finished" 30;                   check NO_AUDIENCE "\[CONCERT\] number 1/2 finished, spectators 0"
check NO_AUDIENCE_END "\[CONCERT\] finished: bowed"
if seen "number 2/2 starts"; then RESULT+="NO_AUDIENCE_SECOND_FAIL"$'\n'; else RESULT+="NO_AUDIENCE_SECOND_OK"$'\n'; fi

# --- укрытие игрока: каменная комната с дверью и табличкой ---
send "$FAR run fill ~14 ~-1 ~-4 ~23 ~4 ~5 minecraft:stone_bricks hollow" 1
send "$FAR run fill ~14 ~ ~ ~14 ~1 ~ minecraft:air" 1
send "$FAR run setblock ~18 ~1 ~-3 minecraft:oak_wall_sign[facing=south]{front_text:{messages:[\"Укрытие\",\"\",\"\",\"\"]}}" 1
mark; send "$FAR run bpla concert stage" 6
send "$FAR run bpla shelter drill 15" 1
waitfor "starts in shelter" 60;                      check SIGN_SHELTER "\[CONCERT\] number 1/2 starts in shelter sign"
if seen "did not reach the shelter"; then RESULT+="SIGN_SHELTER_WALK_FAIL"$'\n'; else RESULT+="SIGN_SHELTER_WALK_OK"$'\n'; fi
send "bpla concert stop" 2

# --- рядом только погреб: дива и двое танцоров поют там (саванна, дикий грунт у другой деревни) ---
send "forceload add 1340 -230 1450 -110" 15
CEL="execute positioned 1396 79 -171"
mark; send "$CEL run bpla shelter cellar" 4;         check CELLAR_BUILT "построено: погреб"
send "execute positioned 1396 79 -160 positioned over motion_blocking_no_leaves run bpla concert stage" 8
send "$CEL run bpla shelter drill 20" 1
waitfor "starts in shelter" 70;                      check CELLAR_CONCERT "\[CONCERT\] number 1/2 starts in shelter cellar"
send "execute if entity @e[type=bpla_threat:performer]" 1; check CELLAR_THREE_ARTISTS "Test passed, count: 3|Test passed. Count: 3"
send "bpla concert stop" 2

# --- падение сервера посреди ночного концерта: артистов и невидимого света над сценой после запуска нет ---
send "time set 18000" 2
mark; send "$STAGE run bpla concert stage" 10
send "execute if entity @e[type=bpla_threat:performer]" 1
send "save-all flush" 8
for p in $(pgrep -x java); do [ "$(readlink /proc/$p/cwd)" = "$PWD/run" ] && kill -9 "$p" && echo "killed $p" >> $LOG; done
exec 7>&-
sleep 10
launch server8.log
sleep 12
mark; send "bpla difficulty" 1;                      check DIFFICULTY_AFTER_RESTART "DIFFICULTY hard "
mark; send "bpla concert status" 1;                  check CRASH_CONCERT_OVER "CONCERT_STATUS Концерта нет"
send "execute unless entity @e[type=bpla_threat:performer] run say CRASH_PERFORMERS_GONE" 1; check CRASH_PERFORMERS_GONE "CRASH_PERFORMERS_GONE"
mark; send "$STAGE run fill ~-8 ~-2 ~-8 ~8 ~8 ~8 minecraft:air replace minecraft:light" 2; check CRASH_LIGHTS_GONE "No blocks were filled"
send "bpla difficulty normal" 1; infile DIFFICULTY_BACK_TO_NORMAL '"difficulty": "normal"'
send "stop" 5
exec 7>&-
wait
echo "=== концерты и сложность ==="
grep -hE "\[CONCERT\]|DIFFICULTY |CONCERT_STATUS|SHELTER_STATUS|PERF concert|filled" server7.log server8.log | grep -v "System chat\|>>>" | cut -c1-330
grep -hE "Exception|ERROR|WARN.*bpla" server7.log server8.log | grep -v "No key layers" | head -30
echo "=== итог ==="
echo "$RESULT"
echo "провалено: $(grep -c FAIL <<< "$RESULT"), прошло: $(grep -c _OK <<< "$RESULT")"
[ "$(grep -c _OK <<< "$RESULT")" -gt 0 ] && ! grep -q FAIL <<< "$RESULT"
