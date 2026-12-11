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
  data/minecraft/loot_table/chests/village/village_plains_house.json data/minecraft/loot_table/chests/stronghold_library.json data/minecraft/loot_table/chests/ancient_city.json ; do
  unzip -o -q "$C" "$f" 2>/dev/null || echo "missing $f"
done
ls -R /tmp/out/data | head -40
echo "=== fabric events ==="
for j in $(find ~/.gradle -name "fabric-entity-events*.jar" | grep -v sources); do unzip -l "$j" | awk '{print $4}' | grep -i "ServerLivingEntityEvents\|ServerPlayerEvents" ; javap -classpath "$j:$CP" -public net.fabricmc.fabric.api.entity.event.v1.ServerLivingEntityEvents 2>&1 | head -20; done
echo "=== Mob protected ==="
javap -classpath "$CP" -protected net.minecraft.world.entity.Mob | grep -E "mobInteract|setDropChance|goalSelector|targetSelector|registerGoals|getAmbientSound|getHurtSound|getDeathSound" 
javap -classpath "$CP" -protected net.minecraft.world.entity.LivingEntity | grep -E "getHurtSound|getDeathSound|dropCustomDeathLoot|actuallyHurt"
echo "=== class lookup 2 ==="
unzip -l "$C" | awk '{print $4}' | grep -E "/(Snowball|ThrowableItemProjectile|AbstractVillager|WanderingTrader|SnowballItem|ThrownItemRenderer)\.class$"
unzip -l "$K" | awk '{print $4}' | grep -E "ThrownItemRenderer|assets/minecraft/items/snowball.json|assets/minecraft/models/item/snowball.json"
mkdir -p /tmp/out/data/client && cd /tmp/out/data/client && unzip -o -q "$K" assets/minecraft/items/snowball.json assets/minecraft/models/item/snowball.json assets/minecraft/items/written_book.json 2>/dev/null; ls -R /tmp/out/data/client | head
for j in $(find ~/.gradle -name "fabric-item-group*.jar" | grep -v sources); do unzip -l "$j" | awk '{print $4}' | grep -i "ItemGroupEvents"; javap -classpath "$j:$CP" -public net.fabricmc.fabric.api.itemgroup.v1.ItemGroupEvents 2>&1 | head; done
echo "=== Level time ==="
javap -classpath "$CP" -public net.minecraft.world.level.Level | grep -iE "time|night|bright|isDay"
javap -classpath "$CP" -public net.minecraft.world.level.LevelTimeAccess 2>&1 | head -20
echo "=== Merchant menu ==="
javap -classpath "$CP" -public net.minecraft.world.entity.player.Player | grep -iE "openMerchant|sendMerchantOffers"
javap -classpath "$CP" -public net.minecraft.server.level.ServerPlayer | grep -iE "openMerchant|sendMerchantOffers|openMenu"
echo "=== v5 api ==="
javap -classpath "$CP" -protected net.minecraft.world.entity.projectile.throwableitemprojectile.ThrowableItemProjectile
javap -classpath "$CP" -protected net.minecraft.world.entity.projectile.throwableitemprojectile.ThrowableProjectile 2>&1 | head -40
javap -classpath "$CP" -public net.minecraft.world.entity.projectile.Projectile | grep -E "shootFrom|shoot\("
javap -classpath "$CP" -public net.minecraft.world.item.trading.Merchant
javap -classpath "$CP" -public net.minecraft.world.item.Items | grep -iE "wool|_log |firework|emerald |potion " | head -30
javap -classpath "$CP" -public net.minecraft.world.level.block.Blocks | grep -iE "wool" | head
unzip -l "$C" | awk '{print $4}' | grep -iE "wool" | head
for j in $(find ~/.gradle -name "fabric-item-group*.jar" -o -name "fabric-creative*.jar" | grep -v sources); do echo "JAR $j"; unzip -l "$j" | awk '{print $4}' | grep "\.class$" | head -20; done
javap -classpath "$CP" -public net.minecraft.world.level.block.BaseFireBlock | grep -E "static"
javap -classpath "$CP" -public net.minecraft.world.item.alchemy.PotionContents | grep -E "static|public net" | head -10
javap -classpath "$CP" -public net.minecraft.util.random.WeightedList | grep static | head
echo "=== creative tab ==="
for j in $(find ~/.gradle -name "fabric-creative-tab-api-v1*.jar" | grep -v sources | head -1); do javap -classpath "$j:$CP" -public net.fabricmc.fabric.api.creativetab.v1.CreativeModeTabEvents 'net.fabricmc.fabric.api.creativetab.v1.CreativeModeTabEvents$ModifyOutput' net.fabricmc.fabric.api.creativetab.v1.FabricCreativeModeTabOutput; done
echo "=== v6 api ==="
javap -classpath "$CP" -public net.minecraft.world.level.block.entity.BlockEntity | grep -E "save|load|static|Components|setChanged"
javap -classpath "$CP" -public net.minecraft.world.level.storage.TagValueOutput | grep -E "static|public"
javap -classpath "$CP" -public net.minecraft.world.level.storage.TagValueInput | grep -E "static"
javap -classpath "$CP" -public net.minecraft.util.ProblemReporter | head -20
javap -classpath "$CP" -public net.minecraft.nbt.NbtUtils | grep -E "BlockState"
javap -classpath "$CP" -public net.minecraft.nbt.NbtIo | grep -E "static"
javap -classpath "$CP" -public net.minecraft.world.entity.Entity | grep -E "save|load\(|setUUID|saveAsPassenger|getEncodeId"
javap -classpath "$CP" -public net.minecraft.world.entity.EntityType | grep -E "static.*(load|create)"
javap -classpath "$CP" -public net.minecraft.world.entity.EntitySpawnReason | head -5
javap -classpath "$CP" -public net.minecraft.world.Clearable
javap -classpath "$CP" -public net.minecraft.world.entity.decoration.ArmorStand | head -30
javap -classpath "$CP" -public net.minecraft.world.level.Level | grep -E "explode\(|isBrightOutside|getDayTime"
javap -classpath "$CP" -public net.minecraft.server.MinecraftServer | grep -E "getWorldPath|registryAccess"
javap -classpath "$CP" -public net.minecraft.world.level.storage.LevelResource | grep static
javap -classpath "$CP" -public net.minecraft.world.level.block.entity.BeaconBlockEntity | grep -iE "level|beam"
javap -classpath "$CP" -protected net.minecraft.client.model.monster.illager.IllagerModel 2>&1 | head -30
unzip -l "$K" | awk '{print $4}' | grep -iE "client/model/.*(Villager|Illager)|renderer/entity/.*(Villager|Illager|Vindicator|Pillager).*class$" | head -20
javap -classpath "$CP" -public net.minecraft.client.model.npc.VillagerModel 2>&1 | head -30
echo "=== v6b ==="
javap -classpath "$CP" -public net.minecraft.resources.ResourceKey | grep -E "public"
javap -classpath "$CP" -public net.minecraft.nbt.CompoundTag | grep -E "getStringOr|getListOrEmpty|getCompoundOrEmpty|getLongOr|contains"
javap -classpath "$CP" -public net.minecraft.world.entity.EntitySpawnReason | grep LOAD
echo "=== v7 api ==="
javap -classpath "$CP" -public net.minecraft.world.level.ChunkPos | grep -E "public|static" | head -30
javap -classpath "$CP" -public net.minecraft.nbt.CompoundTag | grep -E "LongArray"
javap -classpath "$CP" -public net.minecraft.world.level.chunk.ChunkGenerator | grep -E "findNearestMapStructure|getBaseHeight|getFirstOccupiedHeight"
javap -classpath "$CP" -c net.minecraft.world.level.chunk.ChunkGenerator | grep -A12 "void createReferences" | head -14
for j in $(find ~/.gradle -name "fabric-lifecycle-events*.jar" | grep -v sources | head -1); do javap -classpath "$j:$CP" -public 'net.fabricmc.fabric.api.event.lifecycle.v1.ServerChunkEvents' 'net.fabricmc.fabric.api.event.lifecycle.v1.ServerChunkEvents$Load'; done
javap -classpath "$CP" -public net.minecraft.server.level.ServerPlayer | grep -E "hasDisconnected"
echo "=== v8 api ==="
javap -classpath "$CP" -public net.minecraft.world.entity.decoration.painting.Painting 2>&1 | head -40
javap -classpath "$CP" -public net.minecraft.world.entity.decoration.Painting 2>&1 | head -40
unzip -l "$C" | awk '{print $4}' | grep -E "/(Painting|ItemFrame|GlowItemFrame|HangingEntity|PaintingVariant|PaintingVariants|TreeFeatures|TagParser|CampfireBlockEntity|AbstractFurnaceBlockEntity)\.class$"
for c in $(unzip -l "$C" | awk '{print $4}' | grep -E "/(Painting|ItemFrame|PaintingVariants|TreeFeatures|TagParser|HangingEntity)\.class$" | sed 's#\.class##; s#/#.#g'); do echo "--- $c"; javap -classpath "$CP" -public "$c" 2>&1 | grep -vE "^\s*$" | head -60; done
javap -classpath "$CP" -c -p net.minecraft.world.level.block.entity.CampfireBlockEntity | grep -E "ldc|Method .*(load|save)|cookTick|private|public" | head -60
javap -classpath "$CP" -c -p net.minecraft.world.level.block.entity.AbstractFurnaceBlockEntity | grep -E "ldc " | head -30
javap -classpath "$CP" -public net.minecraft.world.level.levelgen.feature.ConfiguredFeature | grep -E "place"
javap -classpath "$CP" -public net.minecraft.server.level.ServerLevel | grep -E "sendParticles"
javap -classpath "$CP" -public net.minecraft.core.particles.ParticleTypes | grep -E "FLASH|CAMPFIRE"
echo "=== v8b ==="
javap -classpath "$CP" -public net.minecraft.world.level.levelgen.feature.Feature | grep -E "place|class|static.*Feature<" | head -20
javap -classpath "$CP" -public net.minecraft.core.registries.Registries | grep -iE "FEATURE|PAINTING"
unzip -l "$C" | awk '{print $4}' | grep -E "levelgen/feature/[A-Za-z]*Feature(Type)?\.class$" | head -20
javap -classpath "$CP" -c -p net.minecraft.world.level.block.entity.AbstractFurnaceBlockEntity | grep -B2 -A3 "lit_time_remaining" | head -30
echo "=== block ids ==="
unzip -l "$C" | awk '{print $4}' | grep -E "^data/minecraft/loot_table/blocks/.*\.json$" | sed 's#data/minecraft/loot_table/blocks/##; s#\.json##' | tr '\n' ' '
echo
echo "=== v9 api (TCC) ==="
for c in net.minecraft.world.entity.Leashable net.minecraft.world.entity.npc.villager.Villager net.minecraft.world.entity.npc.villager.AbstractVillager \
         net.minecraft.server.level.ServerBossEvent net.minecraft.world.BossEvent net.minecraft.world.entity.ai.goal.MeleeAttackGoal \
         net.minecraft.world.entity.ai.goal.target.NearestAttackableTargetGoal net.minecraft.world.entity.ai.goal.target.HurtByTargetGoal \
         net.minecraft.world.entity.ai.gossip.GossipType net.minecraft.world.entity.ai.gossip.GossipContainer \
         net.minecraft.world.entity.animal.golem.IronGolem net.minecraft.world.entity.monster.Enemy \
         net.minecraft.world.entity.ai.attributes.Attributes net.minecraft.world.effect.MobEffects \
         net.minecraft.world.level.portal.TeleportTransition net.minecraft.world.entity.Relative \
         net.minecraft.client.model.geom.builders.CubeListBuilder net.minecraft.client.model.geom.builders.PartDefinition \
         net.minecraft.client.renderer.entity.EntityRenderer net.minecraft.world.entity.npc.villager.VillagerData \
         net.minecraft.world.entity.npc.villager.VillagerProfession net.minecraft.world.entity.ai.village.poi.PoiManager \
         net.minecraft.world.entity.ai.village.poi.PoiTypes net.minecraft.world.level.dimension.LevelStem; do
  echo "--- $c"; javap -classpath "$CP" -public "$c" 2>&1 | grep -vE "^\s*$" | head -90
done
javap -classpath "$CP" -public net.minecraft.world.entity.Entity | grep -E "teleport|changeDimension|setLeash|Leash"
javap -classpath "$CP" -public net.minecraft.world.entity.Mob | grep -iE "leash|setPersistence|setCanPickUpLoot|setGuaranteedDrop|setDropChance"
javap -classpath "$CP" -public net.minecraft.server.level.ServerPlayer | grep -E "teleport|setRespawnPosition|getRespawnConfig|drop\("
javap -classpath "$CP" -public net.minecraft.server.MinecraftServer | grep -E "getLevel|levelKeys|getAllLevels"
unzip -l "$C" | awk '{print $4}' | grep -E "/(Leashable|IronGolem|GossipType|TeleportTransition|VillagerProfession)\.class$"
echo "=== v10 api (TCC 2) ==="
for c in net.minecraft.world.entity.ai.Brain net.minecraft.world.entity.ai.navigation.GroundPathNavigation \
         net.minecraft.world.item.component.ItemLore net.minecraft.core.particles.DustParticleOptions \
         net.minecraft.world.level.block.BellBlock net.minecraft.world.entity.ai.goal.OpenDoorGoal \
         net.minecraft.world.level.dimension.DimensionType net.minecraft.server.level.ServerLevel; do
  echo "--- $c"; javap -classpath "$CP" -public "$c" 2>&1 | grep -vE "^\s*$" | head -120
done
javap -classpath "$CP" -protected net.minecraft.world.entity.Entity | grep -E "startRiding|stopRiding|getPassengerAttachmentPoint|canAddPassenger|snapTo|teleportTo|ejectPassengers|hurtMarked|isPickable|noPhysics"
javap -classpath "$CP" -protected net.minecraft.world.entity.LivingEntity | grep -E " swing|knockback|void die|addEffect|removeEffect|setYBodyRot|setYHeadRot"
javap -classpath "$CP" -protected net.minecraft.world.entity.Mob | grep -E "doHurtTarget|setTarget|getNavigation|getLookControl"
javap -classpath "$CP" -public net.minecraft.sounds.SoundEvents | grep -E "RAID_HORN|LEASH|LEAD_|PISTON_|VILLAGER_CELEBRATE|VILLAGER_HURT|NOTE_BLOCK_BASS|PLAYER_HURT |PLAYER_DEATH "
javap -classpath "$CP" -public net.minecraft.world.entity.ai.memory.MemoryModuleType | grep -E "HEARD_BELL|HIDING|WALK_TARGET"
javap -classpath "$CP" -public net.minecraft.server.level.ServerPlayer | grep -E " drop\(|teleportTo|displayClientMessage|sendOverlay"
echo "=== v11 api ==="
javap -classpath "$CP" -protected net.minecraft.world.entity.Entity | grep -iE "motion|impulse|hurtMarked|invulnerab|riding|passenger"
javap -classpath "$CP" -protected net.minecraft.world.entity.LivingEntity | grep -iE "swing|knockback"
for c in net.minecraft.network.protocol.game.ClientboundSetEntityMotionPacket net.minecraft.world.clock.ServerClockManager net.minecraft.world.clock.WorldClock net.minecraft.world.clock.WorldClocks; do
  echo "--- $c"; javap -classpath "$CP" -public "$c" 2>&1 | grep -vE "^\s*$" | head -40
done
javap -classpath "$CP" -public net.minecraft.world.level.Level | grep -iE "time|clock|bright|dark"
echo "=== v12 api ==="
javap -classpath "$CP" -public net.minecraft.world.item.component.SwingAnimation 2>&1 | head -30
javap -classpath "$CP" -c net.minecraft.world.entity.ai.goal.MeleeAttackGoal | grep -E "invoke.*(swing|Swing)" | head
echo "=== v13 api (camp) ==="
javap -classpath "$CP" -public net.minecraft.server.level.ServerPlayer | grep -iE "gamemode|GameType|setCamera|isChangingDimension|respawn"
javap -classpath "$CP" -public net.minecraft.server.level.ServerPlayerGameMode | head -30
javap -classpath "$CP" -public net.minecraft.world.entity.player.Inventory | head -60
javap -classpath "$CP" -protected net.minecraft.world.entity.LivingEntity | grep -iE "sleep|lineOfSight|hasLineOfSight"
javap -classpath "$CP" -public net.minecraft.world.entity.Entity | grep -iE "shift|crouch|discrete|isSteppingCarefully|hasLineOfSight"
javap -classpath "$CP" -public net.minecraft.resources.RegistryOps | head -20
javap -classpath "$CP" -public net.minecraft.world.item.ItemStack | grep -iE "CODEC|parse|save\("
javap -classpath "$CP" -public net.minecraft.world.damagesource.DamageSource | head -30
javap -classpath "$CP" -public net.minecraft.world.damagesource.DamageSources | grep -iE "source\(|generic|fellOutOfWorld|explosion" | head
javap -classpath "$CP" -public net.minecraft.core.HolderLookup\$Provider | head -20
for j in $(find ~/.gradle -name "fabric-events-interaction*.jar" | grep -v sources | head -1); do javap -classpath "$j" -public net.fabricmc.fabric.api.event.player.UseBlockCallback net.fabricmc.fabric.api.event.player.UseEntityCallback net.fabricmc.fabric.api.event.player.PlayerBlockBreakEvents 2>&1 | head -40; done
for j in $(find ~/.gradle -name "fabric-entity-events*.jar" | grep -v sources | head -1); do javap -classpath "$j" -public net.fabricmc.fabric.api.entity.event.v1.ServerPlayerEvents net.fabricmc.fabric.api.entity.event.v1.ServerEntityWorldChangeEvents 2>&1 | head -40; done
unzip -p "$C" data/minecraft/dimension_type/overworld.json 2>/dev/null | head -40
unzip -l "$C" | grep -E "dimension_type|worldgen/flat" | head
echo "=== v14 ==="
javap -classpath "$CP" -public net.minecraft.world.entity.Entity | grep -iE "tags|addTag"
javap -classpath "$CP" -public net.minecraft.world.level.GameType | head -30
javap -classpath "$CP" -public net.minecraft.world.entity.npc.villager.VillagerData | grep -iE "with"
echo "=== v15 api ==="
unzip -l "$K" | awk '{print $4}' | grep -E "rendertype/RenderType[s]?\.class|renderer/RenderType[s]?\.class" | head
for c in net.minecraft.client.model.EntityModel net.minecraft.client.model.Model; do javap -classpath "$CP" -protected $c 2>&1 | head -30; done
for c in net.minecraft.client.renderer.rendertype.RenderTypes net.minecraft.client.renderer.RenderType net.minecraft.client.renderer.RenderTypes; do javap -classpath "$CP" -public $c 2>&1 | grep -iE "class|entityTranslucent|entityCutout" | head -8; done
javap -classpath "$CP" -protected net.minecraft.client.renderer.entity.LivingEntityRenderer | grep -iE "getRenderType|isBodyVisible|shouldShowName"
javap -classpath "$CP" -public net.minecraft.server.MinecraftServer | grep -iE "tick.*time|averageTick|getTickTimes|tickRateManager|getCurrentSmoothedTickTime"
javap -classpath "$CP" -public net.minecraft.world.level.block.DoorBlock | grep -iE "setOpen|isOpen|static"
javap -classpath "$CP" -public net.minecraft.world.entity.ai.village.poi.PoiManager | grep -iE "find|getInRange|static" | head
javap -classpath "$CP" -public net.minecraft.world.entity.ai.memory.MemoryModuleType | grep -iE "HOME|HIDING|HEARD_BELL|NEAREST_BED" | head
echo "=== v16 saveddata / block entity events ==="
javap -classpath "$CP" -public net.minecraft.world.level.saveddata.SavedData
javap -classpath "$CP" -public net.minecraft.world.level.saveddata.SavedDataType
javap -classpath "$CP" -public net.minecraft.world.level.storage.SavedDataStorage
for j in $(find ~/.gradle -name "fabric-lifecycle-events*.jar" | grep -v sources | head -1); do javap -classpath "$j:$CP" -public 'net.fabricmc.fabric.api.event.lifecycle.v1.ServerBlockEntityEvents' 'net.fabricmc.fabric.api.event.lifecycle.v1.ServerBlockEntityEvents$Load' 'net.fabricmc.fabric.api.event.lifecycle.v1.ServerBlockEntityEvents$Unload'; done
