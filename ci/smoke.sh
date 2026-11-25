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
send "forceload add -32 -32 32 32" 3
send "gamerule mob_griefing true" 1
send "fill 10 -60 10 16 -56 16 minecraft:oak_planks" 2
send "summon minecraft:creeper 2 -60 2" 1
send "summon minecraft:sheep -6 -60 -6" 1
send "summon minecraft:villager -10 -60 8" 1
send "bpla start 60" 20
send "bpla status" 2
send "execute positioned 0 -45 0 run bpla spawn" 1
send "execute positioned 5 -45 5 run bpla spawn" 1
send "execute positioned -5 -45 5 run bpla spawn" 1
send "execute if entity @e[type=bpla_threat:drone] run say DRONES_PRESENT" 30
send "execute unless block 13 -56 13 minecraft:oak_planks run say ROOF_CENTER_HIT" 1
send "execute unless entity @e[type=minecraft:sheep] run say SHEEP_GONE" 1
send "execute unless entity @e[type=minecraft:villager] run say VILLAGER_GONE" 1
send "bpla stop" 8
send "execute if entity @e[type=minecraft:creeper] run say CREEPERS_BACK" 2
send "stop" 20
exec 3>&-
wait
echo "=== exceptions ==="; grep -nE "Exception|ERROR|Caused by" server.log | head -40
