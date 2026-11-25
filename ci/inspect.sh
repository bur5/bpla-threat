#!/usr/bin/env bash
# Диагностика API Minecraft: сигнатуры нужных классов из jar игры
C=$(find ~/.gradle -name "minecraft-common-deobf-*.jar" | grep -v sources | head -1)
K=$(find ~/.gradle -name "minecraft-clientonly-deobf-*.jar" | grep -v sources | head -1)
CP="$C:$K"
echo "CP: $CP"
echo "=== classes matching ==="
unzip -l "$C" | awk '{print $4}' | grep -E "EntityType|[Pp]ermission|/Creeper\.class|EntityTypes" | head -60
echo "=== EntityType creeper ==="
javap -classpath "$CP" -public net.minecraft.world.entity.EntityType | grep -i creep
while read -r cls; do
  [ -z "$cls" ] && continue
  echo "=== $cls ==="
  javap -classpath "$CP" -public "$cls" 2>&1 | head -150
done < ci/classes.txt
echo "=== fabric api: model layer classes ==="
for j in $(find ~/.gradle -name "fabric-*rendering*.jar" -o -name "fabric-model*.jar" | grep -v sources); do
  echo "## $j"; unzip -l "$j" | awk '{print $4}' | grep -iE "ModelLayer|EntityRenderer" 
done
for j in $(find ~/.gradle -name "fabric-*rendering*.jar" | grep -v sources); do
  for c in $(unzip -l "$j" | awk '{print $4}' | grep -iE "ModelLayer.*Registry\.class$|EntityRendererRegistry\.class$" | sed 's/\.class$//; s#/#.#g'); do
    echo "=== $c ==="; javap -classpath "$j:$CP" -public "$c"
  done
done
echo "=== Sound.getAttenuationDistance ==="
javap -classpath "$CP" -c -p net.minecraft.client.resources.sounds.Sound 2>&1 | grep -A14 "getAttenuationDistance(float)"
echo "=== SoundEngine linear attenuation ==="
javap -classpath "$CP" -c -p net.minecraft.client.sounds.SoundEngine 2>&1 | grep -n -B8 -A2 "LinearAttenuation\|setLinear" | head -40
