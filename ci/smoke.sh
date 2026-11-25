#!/usr/bin/env bash
# Автотест: запускает сервер с модом, объявляет тревогу, спавнит крипера и дрона, проверяет лог на ошибки
set -u
mkdir -p run
echo "eula=true" > run/eula.txt
printf 'online-mode=false\nlevel-type=minecraft\\:flat\nspawn-protection=0\ndifficulty=normal\n' > run/server.properties
rm -f /tmp/srvin; mkfifo /tmp/srvin
(timeout 900 ./gradlew runServer --console=plain < /tmp/srvin > server.log 2>&1; echo "EXIT $?" >> server.log) &
exec 3>/tmp/srvin
for i in $(seq 1 120); do grep -q "Done (" server.log && break; sleep 5; done
send(){ echo "$1" >&3; echo ">>> $1" >> server.log; sleep "${2:-2}"; }
send "forceload add -16 -16 16 16" 3
send "summon minecraft:creeper 2 -60 2" 2
send "summon minecraft:creeper 4 -60 4" 2
send "bpla start 30" 20
send "bpla status" 3
send "execute positioned 0 -55 0 run bpla spawn" 3
send "execute if entity @e[type=bpla_threat:drone] run say DRONES_PRESENT" 2
send "execute if entity @e[type=minecraft:creeper] run say CREEPERS_PRESENT" 20
send "bpla stop" 8
send "execute if entity @e[type=bpla_threat:drone] run say DRONES_STILL_PRESENT" 2
send "execute if entity @e[type=minecraft:creeper] run say CREEPERS_BACK" 2
send "stop" 20
exec 3>&-
wait
echo "=== exceptions ==="; grep -nE "Exception|ERROR|Caused by" server.log | head -40
