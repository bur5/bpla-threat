#!/usr/bin/env bash
# Итог автотестов: сверяет отметки в логах серверов и завершает сборку ошибкой, если чего-то не хватает.
# Раньше шаги автотеста шли с continue-on-error и никто не проверял результат: CI был зелёным, даже если сервер упал.
set -u
bad=0
miss(){ echo "НЕТ: $1"; bad=$((bad + 1)); }
seen(){ grep -v ">>>" "$1" 2>/dev/null | grep -qE "$2"; }

echo "=== отметки сценариев (server.log, server3.log, server4.log) ==="
n=0
for m in $(grep -oE 'say_if .*"[A-Z][A-Z0-9_]+"' ci/smoke.sh | grep -oE '[A-Z][A-Z0-9_]+"$' | tr -d '"' | sort -u); do
  n=$((n + 1)); seen server.log "\] $m\$" || miss "$m"
done
seen server3.log "\] CRASH_DAMAGED\$" || miss CRASH_DAMAGED
seen server4.log "\] CRASH_RESTORE_OK\$" || miss CRASH_RESTORE_OK
echo "ожидалось: $((n + 2))"

echo "=== автотесты ревью (server2.log, server2b.log) ==="
grep -hE "SELFTEST[_ ]" server2.log server2b.log 2>/dev/null | grep -v ">>>" | sed 's/.*(bpla_threat) //'
for t in HOME_OVERWORLD HOME_NETHER OFFLINE_ITEMS GATES RESTORE_SECOND_HIT RESTORE_SPILL RESTORE_FIRST_CHEST RESTORE_WATERLOGGED HELD_SAVED HELD_RETURNED; do
  seen server2.log "SELFTEST $t OK" || miss "SELFTEST $t"
done
seen server2b.log "SELFTEST MAIDAN_CRASH OK" || miss "SELFTEST MAIDAN_CRASH"

echo "=== Майдан, созданный генератором мира: сверка с шаблоном ==="
line=$(grep -v ">>>" server2.log 2>/dev/null | grep -oE "MAIDAN_CHECK at .*" | head -1); echo "$line"
echo "$line" | awk -F'[ =/]' '{ for (i = 1; i <= NF; i++) { if ($i == "near") { a = $(i+1); b = $(i+2) } if ($i == "far") { c = $(i+1); d = $(i+2) } }
  exit !(b > 100 && a >= b * 0.95 && d > 0 && c >= d * 0.95) }' || miss "MAIDAN_CHECK (совпадение с шаблоном ≥95%)"

echo "=== укрытия ==="
line=$(grep -v ">>>" server5.log 2>/dev/null | grep -oE "SHELTER_CHECK_TOTAL .*" | head -1); echo "$line"
echo "$line" | grep -qE "big=[1-9].*cellars=[1-9].*missing=0" || miss "SHELTER_CHECK_TOTAL (построены и без расхождений)"

echo "=== ошибки мода в логах ==="
err=$(grep -hE "tick failed|SHELTER\] tick failed|SELFTEST .* FAIL|Exception in server tick loop|This crash report" server*.log 2>/dev/null | grep -v ">>>" | sort | uniq -c | head -20)
[ -n "$err" ] && { echo "$err"; miss "в логах есть ошибки (см. выше)"; }

[ "$bad" -eq 0 ] && { echo "ИТОГ: все проверки пройдены"; exit 0; }
echo "ИТОГ: не пройдено проверок: $bad"; exit 1
