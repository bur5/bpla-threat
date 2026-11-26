#!/usr/bin/env bash
C=$(find ~/.gradle -name "minecraft-common-deobf-*.jar" | grep -v sources | head -1)
K=$(find ~/.gradle -name "minecraft-clientonly-deobf-*.jar" | grep -v sources | head -1)
CP="$C:$K"
echo "CP: $CP"
echo "=== class lookup ==="
unzip -l "$C" | awk '{print $4}' | grep -E "/(Villager|Arrow|AbstractArrow|Items|Blocks|SoundEvents|FireworkRocketEntity|Monster|Zombie)\.class$"
while read -r cls; do
  [ -z "$cls" ] && continue
  echo "=== $cls ==="
  javap -classpath "$CP" -public "$cls" 2>&1 | head -700
done < ci/classes.txt
# файлы данных из jar для сверки форматов
mkdir -p /tmp/out/data
cd /tmp/out/data
for f in version.json \
  data/minecraft/advancement/story/root.json data/minecraft/advancement/story/mine_stone.json \
  data/minecraft/worldgen/structure/village_plains.json data/minecraft/worldgen/structure_set/villages.json \
  data/minecraft/worldgen/template_pool/village/plains/town_centers.json \
  data/minecraft/tags/worldgen/biome/has_structure/village_plains.json \
  data/minecraft/structure/village/plains/houses/plains_small_house_1.nbt data/minecraft/structure/village/plains/houses/plains_weaponsmith_1.nbt \
  data/minecraft/loot_table/chests/village/village_plains_house.json ; do
  unzip -o -q "$C" "$f" 2>/dev/null || echo "missing $f"
done
ls -R /tmp/out/data | head -40
echo "=== fabric events ==="
for j in $(find ~/.gradle -name "fabric-entity-events*.jar" | grep -v sources); do unzip -l "$j" | awk '{print $4}' | grep -i "ServerLivingEntityEvents\|ServerPlayerEvents" ; javap -classpath "$j:$CP" -public net.fabricmc.fabric.api.entity.event.v1.ServerLivingEntityEvents 2>&1 | head -20; done
echo "=== Mob protected ==="
javap -classpath "$CP" -protected net.minecraft.world.entity.Mob | grep -E "mobInteract|setDropChance|goalSelector|targetSelector|registerGoals|getAmbientSound|getHurtSound|getDeathSound" 
javap -classpath "$CP" -protected net.minecraft.world.entity.LivingEntity | grep -E "getHurtSound|getDeathSound|dropCustomDeathLoot|actuallyHurt"
