#!/usr/bin/env bash
# Укрытия в деревнях (T-minecraft-8): обычный мир, настоящие деревни. Строим, проверяем каждый блок, учебная тревога,
# удары дронами и ракетами, перезапуск сервера (укрытия не забыты). Итог — в server5.log и server6.log.
set -u
mkdir -p run/config
echo "eula=true" > run/eula.txt
[ -f run/config/bpla_threat.json ] || echo '{"debug": true, "randomEnabled": false, "ballisticRandom": false, "tccEnabled": false}' > run/config/bpla_threat.json
printf 'online-mode=false\nlevel-name=world_shelters\nlevel-seed=bpla-shelters\nlevel-type=minecraft\\:normal\nspawn-protection=0\npause-when-empty-seconds=0\nmax-tick-time=-1\n' > run/server.properties
launch(){ # $1 — лог
  LOG="$1"; rm -f /tmp/srvin5; mkfifo /tmp/srvin5
  (timeout 900 ./gradlew runServer --console=plain < /tmp/srvin5 > "$LOG" 2>&1; echo "EXIT $?" >> "$LOG") &
  exec 6>/tmp/srvin5
  for i in $(seq 1 150); do grep -q "Done (" "$LOG" && break; grep -q "^EXIT" "$LOG" && break; sleep 3; done
}
send(){ echo "$1" >&6; echo ">>> $1" >> "$LOG"; sleep "${2:-2}"; }
waitfor(){ for i in $(seq 1 "$2"); do grep -v ">>>" "$LOG" | grep -q "$1" && return; sleep 2; done; }
launch server5.log
send "bpla shelter check 6" 2
waitfor "SHELTER_CHECK_TOTAL" 180
send "time set day" 1
send "bpla perf shelters_idle" 1
send "bpla shelter status" 1
send "bpla shelter drill 100" 15
send "bpla shelter status" 15
send "bpla shelter status" 15
send "bpla shelter status" 1
send "bpla perf shelters_drill" 1
send "bpla shelter blast" 8
send "bpla shelter status" 60
send "bpla shelter status" 30
send "bpla shelter status" 1
send "bpla restore" 5
# ночь: жители спят — по тревоге встают и тоже бегут вниз
send "time set midnight" 20
send "bpla shelter drill 60" 40
send "bpla shelter status" 40
send "bpla shelter status" 1
send "stop" 5
exec 6>&-
wait
launch server6.log
send "bpla shelter status" 2
send "stop" 5
exec 6>&-
wait
echo "=== укрытия ==="
grep -hE "SHELTER_(CHECK|STATUS|BLAST|NOT)|\[SHELTER\]|PERF shelters" server5.log server6.log | grep -v "System chat\|>>>" | cut -c1-420
grep -hE "Exception|ERROR|WARN.*bpla|Укрытие:" server5.log server6.log | grep -v "No key layers" | head -30
