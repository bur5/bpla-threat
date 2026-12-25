#!/usr/bin/env bash
# Автотест на выделенном сервере: тревога, ПВО, баллистика, Майдан
set -u
mkdir -p run
echo "eula=true" > run/eula.txt
printf 'online-mode=false\nlevel-type=minecraft\\:flat\nspawn-protection=0\ndifficulty=normal\ngenerate-structures=true\npause-when-empty-seconds=0\n' > run/server.properties
mkdir -p run/config && echo '{"debug": true, "randomEnabled": false, "ballisticRandom": false, "missileInterceptChance": 1.0, "tccRaidSeconds": 70, "tccEnabled": false, "concertSongsMin": 1, "concertSongsMax": 1, "concertEncore": false}' > run/config/bpla_threat.json
rm -f /tmp/srvin; mkfifo /tmp/srvin
(timeout 1800 ./gradlew runServer --console=plain < /tmp/srvin > server.log 2>&1; echo "EXIT $?" >> server.log) &
exec 3>/tmp/srvin
for i in $(seq 1 150); do grep -q "Done (" server.log && break; grep -q "^EXIT" server.log && break; sleep 5; done
send(){ echo "$1" >&3; echo ">>> $1" >> server.log; sleep "${2:-2}"; }
say_if(){ send "execute $1 run say $2" 1; }

send "gamerule mob_griefing true" 1
sleep 10
send "bpla perf idle_start" 2
# --- формат таблиц добычи: какой ключ функций понимает игра ---
send "forceload add -48 -48 48 48" 4
for t in maidan_tent maidan_storage maidan_hq maidan_kitchen maidan_selfdefense maidan_medic maidan_clothes maidan_post maidan_hotel maidan_shop maidan_legend maidan_legend maidan_legend maidan_treasure; do send "setblock 0 -50 0 minecraft:chest" 1; send "loot insert 0 -50 0 loot bpla_threat:chests/$t" 1; send "data get block 0 -50 0 Items" 1; send "setblock 0 -50 0 minecraft:air" 1; done
send "forceload add -48 -48 48 48" 4
# --- ПВО: раздатчики со стрелами и фейерверками, табличка-укрытие ---
send "setblock 10 -60 10 minecraft:dispenser[facing=up]" 1
send "item replace block 10 -60 10 container.0 with minecraft:arrow 64" 1
send "setblock 14 -60 10 minecraft:dispenser[facing=up]" 1
send "item replace block 14 -60 10 container.0 with minecraft:firework_rocket 16" 1
send "setblock 20 -60 20 minecraft:oak_sign[rotation=0]{front_text:{messages:[\"Укрытие\",\"\",\"\",\"\"]}}" 1
send "summon minecraft:creeper 2 -60 2" 1
send "summon minecraft:sheep -6 -60 -6" 1
send "bpla start big" 18
for k in 1 2 3; do send "execute positioned 12 -40 30 run bpla spawn" 1; done
send "execute positioned 30 -45 12 run bpla spawn" 25
send "data get block 10 -60 10 Items" 1
send "data get block 14 -60 10 Items" 1
say_if "unless items block 10 -60 10 container.0 minecraft:arrow[count=64]" "AA_ARROWS_USED"
say_if "unless items block 14 -60 10 container.0 minecraft:firework_rocket[count=16]" "AA_FIREWORKS_USED"
send "bpla stop" 6
send "bpla top" 2
# --- ложная тревога ---
send "bpla start small" 25
send "bpla status" 2
send "bpla stop" 4
send "bpla false" 20
send "bpla status" 2
send "bpla stop" 4
# --- баллистика ---
send "bpla ballistic 2" 25
send "bpla status" 2
# одиночные ракеты: воронка и попытка перехвата фейерверками
send "item replace block 14 -60 10 container.1 with minecraft:firework_rocket 16" 1
send "forceload add -96 -96 96 96" 6
send "execute positioned -40 -60 -30 run bpla missile" 10
say_if "unless block -40 -61 -30 minecraft:grass_block" "CRATER_OK"
for k in 1 2 3 4 5 6 7 8 9 10; do send "execute positioned $((10 + k * 3)) -60 30 run bpla missile" 5; done
send "execute positioned 0 -60 80 run bpla missile kinzhal" 8
send "execute positioned 30 -60 80 run bpla missile oreshnik" 12
send "bpla ballistic 3 kinzhal" 3
# --- восстановление после прилёта ---
send "forceload add -112 -16 112 144" 6
send "setblock 14 -60 10 minecraft:air" 1
send "setblock 10 -60 10 minecraft:air" 1
send "fill -10 -60 60 -4 -56 66 minecraft:stone_bricks hollow" 1
send "setblock -7 -59 63 minecraft:chest" 1
send "item replace block -7 -59 63 container.0 with minecraft:diamond 5" 1
send "summon minecraft:cow -7 -55 62 {Tags:[\"rtest\"],NoAI:1b}" 1
send "execute positioned -7 -55 63 run bpla missile" 8
say_if "unless block -7 -56 63 minecraft:stone_bricks" "RESTORE_DAMAGED"
say_if "unless entity @e[type=minecraft:cow,tag=rtest]" "RESTORE_COW_KILLED"
say_if "unless entity @e[type=minecraft:item,x=-30,y=-70,z=40,dx=50,dy=40,dz=50]" "NO_DUPE_DROPS"
send "bpla status" 2
send "bpla restore" 8
say_if "if block -7 -56 63 minecraft:stone_bricks" "RESTORE_BLOCKS_OK"
say_if "if items block -7 -59 63 container.0 minecraft:diamond" "RESTORE_CHEST_OK"
say_if "if entity @e[type=minecraft:cow,tag=rtest]" "RESTORE_COW_OK"
# --- ЗРК на магнетите: достаёт дальше обычного ПВО ---
send "setblock 60 -61 -60 minecraft:lodestone" 1
send "setblock 60 -60 -60 minecraft:dispenser[facing=up]" 1
send "item replace block 60 -60 -60 container.0 with minecraft:firework_rocket 16" 1
send "forceload add 0 -160 112 -16" 4
send "execute positioned 60 -60 -150 run bpla missile" 10
# --- Облава ТЦК: бус, работники, жители на поводке, отъезд ---
send "forceload add -272 136 -112 296" 8
for k in 1 2 3 4 5 6 7; do send "summon minecraft:villager $((-196 + k * 2)) -60 $((206 + (k % 3) * 3))" 1; done
send "setblock -190 -60 200 minecraft:bell[attachment=floor]" 1
send "execute positioned -190 -60 210 run bpla tcc raid" 3
say_if "if entity @e[type=bpla_threat:bus]" "TCC_BUS_OK"
send "bpla tcc status" 25
say_if "if entity @e[type=bpla_threat:tcc]" "TCC_SPAWN_OK"
send "bpla perf raid_arrival" 2
send "bpla tcc status" 30
send "bpla perf raid_active" 1
send "bpla tcc status" 30
send "bpla tcc status" 2
send "bpla tcc retreat" 50
send "bpla tcc status" 25
send "bpla tcc status" 2
say_if "unless entity @e[type=bpla_threat:bus]" "TCC_BUS_GONE"
send "bpla tcc return" 12
send "bpla tcc status" 2
# --- Тест: группа ТЦК против 1 и 2 железных големов (по 3 поединка) ---
send "forceload add -48 -330 240 -270" 10
send "execute positioned -40 -60 -300 run bpla tcc golemtest" 50
send "bpla perf golem_fights" 45
# --- Учебка: постройка в своём измерении, люди, бусы ---
send "bpla camp build" 30
send "execute in bpla_threat:training_camp run forceload add -124 -100 -108 -84" 4
send "execute in bpla_threat:training_camp run forceload add 0 80 16 96" 4
send "execute in bpla_threat:training_camp run forceload add -80 48 -60 72" 8
send "bpla camp status" 2
send "execute in bpla_threat:training_camp if entity @e[type=bpla_threat:tcc]" 1
say_if "in bpla_threat:training_camp if entity @e[type=bpla_threat:tcc]" "CAMP_PEOPLE_OK"
say_if "in bpla_threat:training_camp if entity @e[type=bpla_threat:bus]" "CAMP_BUS_OK"
say_if "in bpla_threat:training_camp if block -116 45 -92 minecraft:iron_bars" "CAMP_FENCE_OK"
send "execute in bpla_threat:training_camp run data get block -116 45 -92" 1
send "bpla perf camp_forceloaded" 12
send "bpla perf camp_forceloaded2" 1
# --- Майдан командой ---
send "forceload add 300 0 479 279" 8
send "forceload add 480 0 655 279" 15
send "execute positioned 300 -60 0 run bpla maidan" 45
say_if "unless block 462 -28 196 minecraft:air" "MONUMENT_OK"
say_if "if entity @e[type=bpla_threat:protester,x=300,y=-100,z=0,dx=344,dy=150,dz=280]" "PROTESTERS_OK"
say_if "if entity @e[type=bpla_threat:protester,x=300,y=-100,z=0,dx=344,dy=150,dz=280,nbt={BplaRole:3}]" "TRADERS_OK"
say_if "if entity @e[type=minecraft:painting,x=300,y=-100,z=0,dx=344,dy=150,dz=280]" "PAINTINGS_OK"
say_if "if entity @e[type=minecraft:item_frame,x=300,y=-100,z=0,dx=344,dy=150,dz=280]" "FRAMES_OK"
send "execute if entity @e[type=minecraft:item_frame,x=300,y=-100,z=0,dx=344,dy=150,dz=280]" 1
send "execute if entity @e[type=minecraft:painting,x=300,y=-100,z=0,dx=344,dy=150,dz=280]" 1
send "execute positioned 461 -60 152 run bpla chant" 3
send "execute positioned 461 -60 152 run bpla chant" 3
send "execute positioned 461 -60 152 run bpla anthem" 25
send "bpla perf maidan_crowd" 1
# --- Концерт: на сцене Майдана (весь номер до поклона) и гастрольный фургон в деревню ---
send "execute positioned 461 -60 160 run bpla concert stage" 3
send "bpla concert status" 14
say_if "if entity @e[type=bpla_threat:performer,nbt={BplaRole:0}]" "CONCERT_DIVA_OK"
send "execute if entity @e[type=bpla_threat:performer,nbt={BplaRole:1}]" 1
send "bpla perf concert_show" 1
send "bpla concert status" 60
send "bpla concert status" 30
send "bpla concert status" 2
say_if "unless entity @e[type=bpla_threat:performer]" "CONCERT_GONE_OK"
# тревога на Майдане: укрытия у сцены нет — артисты прячутся и после отбоя выходят снова
send "execute positioned 461 -60 160 run bpla concert stage" 8
send "execute positioned 461 -60 160 run bpla shelter drill 8" 4
say_if "unless entity @e[type=bpla_threat:performer]" "CONCERT_PAUSE_OK"
sleep 14
say_if "if entity @e[type=bpla_threat:performer,nbt={BplaRole:0}]" "CONCERT_RESUME_OK"
send "bpla concert stop" 2
send "execute positioned -190 -60 212 run bpla concert van" 3
send "bpla concert status" 40
send "bpla concert status" 2
say_if "if entity @e[type=bpla_threat:bus,nbt={BplaVariant:1}]" "CONCERT_VAN_OK"
send "bpla concert status" 20
say_if "if entity @e[type=bpla_threat:performer]" "CONCERT_VAN_TROUPE_OK"
send "bpla concert stop" 4
say_if "unless entity @e[type=bpla_threat:bus,nbt={BplaVariant:1}]" "CONCERT_STOP_OK"
send "give @a bpla_threat:molotov 4" 1
send "summon bpla_threat:molotov 5 -50 5 {Motion:[0.0,-0.5,0.0]}" 6
say_if "if block 5 -60 5 minecraft:fire" "MOLOTOV_FIRE"
say_if "if block 4 -60 5 minecraft:fire" "MOLOTOV_FIRE2"
# Генерация Майдана миром проверяется ниже, в обычном мире (maidancheck). В плоском /place structure всегда отвечал
# «Failed to place structure» (уровень земли ниже моря), а прежняя отметка PLACE_STRUCTURE_OK срабатывала на людей
# соседнего Майдана, построенного командой, — то есть ничего не проверяла.
send "stop" 30
exec 3>&-
wait
# --- второй запуск: обычный мир — естественная генерация Майдана, автотесты ревью (SELFTEST), затем «падение» ---
touch run/bpla_selftest.flag
printf 'online-mode=false\nlevel-name=world_normal\nlevel-seed=bpla-maidan\nlevel-type=minecraft\\:normal\nspawn-protection=0\npause-when-empty-seconds=0\nmax-tick-time=-1\n' > run/server.properties
start_srv(){ # $1 — лог, $2 — fifo
  rm -f "$2"; mkfifo "$2"
  (timeout 900 ./gradlew runServer --console=plain < "$2" > "$1" 2>&1; echo "EXIT $?" >> "$1") &
  exec 5>"$2"
  for i in $(seq 1 150); do grep -q "Done (" "$1" && break; grep -q "^EXIT" "$1" && break; sleep 5; done
}
send5(){ echo "$1" >&5; echo ">>> $1" >> "$LOG5"; sleep "${2:-2}"; }
waitfor(){ for i in $(seq 1 "$2"); do grep -v ">>>" "$LOG5" | grep -qE "$1" && return; grep -q "^EXIT" "$LOG5" && return; sleep 2; done; }
kill_srv(){ # убиваем только java-процесс сервера (рабочая папка run/), без нормальной остановки
  for p in $(pgrep -x java); do [ "$(readlink /proc/$p/cwd)" = "$PWD/run" ] && kill -9 "$p" && echo "killed $p" >> "$1"; done
  exec 5>&-; sleep 10
}
LOG5=server2.log; start_srv server2.log /tmp/srvin2
send5 "locate structure bpla_threat:maidan" 30
send5 "bpla maidancheck" 2
waitfor "MAIDAN_EDGE|Майдан не найден|не зарегистрирован" 150
send5 "bpla_selftest run" 2
waitfor "SELFTEST_DONE|SELFTEST exception" 60
send5 "bpla_selftest maidan_mark" 3
send5 "save-all flush" 15
kill_srv server2.log
LOG5=server2b.log; start_srv server2b.log /tmp/srvin2b
send5 "bpla_selftest maidan_verify" 2
waitfor "SELFTEST MAIDAN_CRASH" 60
send5 "stop" 5
exec 5>&-
wait
rm -f run/bpla_selftest.flag
# --- третий запуск: «падение» сервера (kill -9) после сохранения мира — воронка не должна потеряться ---
# Раньше данные восстановления писались только при нормальной остановке; теперь — штатным сохранением мира.
printf 'online-mode=false\nlevel-name=world_crash\nlevel-type=minecraft\\:flat\nspawn-protection=0\npause-when-empty-seconds=0\n' > run/server.properties
LOG5=server3.log; start_srv server3.log /tmp/srvin3
send5 "forceload add -32 -32 32 32" 6
send5 "fill -4 -60 -4 4 -56 4 minecraft:stone_bricks hollow" 1
send5 "execute positioned 0 -55 0 run bpla missile" 10
send5 "execute unless block 0 -56 0 minecraft:stone_bricks run say CRASH_DAMAGED" 1
send5 "bpla status" 2
send5 "save-all flush" 10
kill_srv server3.log
ls -la run/world_crash/data run/world_crash/data/bpla_threat >> server3.log 2>&1
LOG5=server4.log; start_srv server4.log /tmp/srvin4
sleep 15
send5 "forceload add -32 -32 32 32" 10
send5 "execute if block 0 -56 0 minecraft:stone_bricks run say CRASH_RESTORE_OK" 1
send5 "bpla status" 2
send5 "stop" 30
exec 5>&-
wait
echo "=== crash test ==="; grep -E "CRASH_|Восстановление|killed|bpla_threat|restore|Exception" server3.log server4.log | grep -v "^.*>>>" | head -30
grep -hE "structure|Exception|ERROR|SELFTEST|MAIDAN_" server2.log server2b.log | grep -v "No key layers\|>>>" | head -40
echo "=== problems ==="; grep -nE "Exception|ERROR|Caused by|Couldn't|Failed|WARN.*bpla" server.log | grep -v "No key layers" | head -60
