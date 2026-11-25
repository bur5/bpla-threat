#!/usr/bin/env bash
# Диагностика API Minecraft: показывает сигнатуры нужных классов из jar игры
JAR=$(find ~/.gradle -name "*.jar" -path "*minecraft*" 2>/dev/null | xargs ls -S 2>/dev/null | grep -v sources | head -1)
echo "JAR: $JAR"
find ~/.gradle -name "*.jar" -path "*minecraft*" 2>/dev/null | grep -v sources | head -20
[ -z "$JAR" ] && exit 0
echo "=== classes matching ==="
unzip -l "$JAR" | awk '{print $4}' | grep -E "EntityType|[Pp]ermission|/Creeper|BossEvent" | head -60
while read -r cls; do
  [ -z "$cls" ] && continue
  echo "=== $cls ==="
  javap -classpath "$JAR" -public "$cls" 2>&1 | head -150
done < ci/classes.txt
