package com.bpla.threat;

import com.bpla.threat.entity.DroneEntity;
import com.bpla.threat.entity.MissileEntity;
import com.bpla.threat.entity.ProtesterEntity;
import com.bpla.threat.maidan.MaidanLife;
import com.bpla.threat.maidan.ModStructures;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.fabricmc.fabric.api.entity.event.v1.ServerLivingEntityEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.object.builder.v1.entity.FabricDefaultAttributeRegistry;
import net.minecraft.resources.Identifier;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.monster.Creeper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class BplaThreat implements ModInitializer {
    public static final String MOD_ID = "bpla_threat";
    public static final Logger LOG = LoggerFactory.getLogger(MOD_ID);

    private static int shelterErrors;

    public static Identifier id(String path) {
        return Identifier.fromNamespaceAndPath(MOD_ID, path);
    }

    @Override
    public void onInitialize() {
        BplaConfig.load();
        ModSounds.init();
        ModItems.init();
        ModDiscs.init();
        ModEntities.init();
        net.fabricmc.fabric.api.creativetab.v1.CreativeModeTabEvents.modifyOutputEvent(net.minecraft.world.item.CreativeModeTabs.COMBAT)
                .register(out -> out.accept(ModItems.MOLOTOV));
        net.fabricmc.fabric.api.creativetab.v1.CreativeModeTabEvents.modifyOutputEvent(net.minecraft.world.item.CreativeModeTabs.TOOLS_AND_UTILITIES)
                .register(out -> ModDiscs.DISCS.forEach(out::accept));
        ModStructures.init();
        FabricDefaultAttributeRegistry.register(ModEntities.DRONE, Creeper.createAttributes());
        FabricDefaultAttributeRegistry.register(ModEntities.MISSILE, Mob.createMobAttributes());
        FabricDefaultAttributeRegistry.register(ModEntities.PROTESTER, ProtesterEntity.createAttributes());
        FabricDefaultAttributeRegistry.register(ModEntities.TCC, com.bpla.threat.entity.TccEntity.createAttributes());
        FabricDefaultAttributeRegistry.register(ModEntities.BUS, com.bpla.threat.entity.BusEntity.createAttributes());
        FabricDefaultAttributeRegistry.register(ModEntities.PERFORMER, com.bpla.threat.entity.PerformerEntity.createAttributes());
        com.bpla.threat.concert.ConcertTracks.init();

        ServerTickEvents.START_SERVER_TICK.register(server -> Perf.startTick());
        ServerTickEvents.END_SERVER_TICK.register(server -> {
            Perf.section("threat", () -> {
                ThreatManager.tick(server);
                BallisticManager.tick(server);
                AirDefense.tick(server);
                ShelterManager.tick(server);
            });
            Perf.section("shelters", () -> {
                try {
                    com.bpla.threat.shelter.VillageShelters.tick(server);
                    com.bpla.threat.shelter.ShelterEvacuation.tick(server);
                } catch (RuntimeException e) {            // укрытия не должны ронять сервер
                    if (shelterErrors++ < 5) LOG.error("[SHELTER] tick failed", e);
                }
            });
            Perf.section("maidan", () -> {
                MaidanLife.tick(server);
                com.bpla.threat.maidan.MaidanFar.tick(server);
            });
            BplaStats.tick(server);
            Restore.tick(server);
            Perf.section("raids", () -> {
                try {
                    com.bpla.threat.tcc.TccRaids.tick(server);
                } catch (RuntimeException e) {            // облава не должна ронять сервер
                    LOG.error("[TCC] tick failed", e);
                    com.bpla.threat.tcc.TccRaids.abort("error");
                }
            });
            Perf.section("camp", () -> {
                try {
                    com.bpla.threat.tcc.TccReturn.tick(server);
                    com.bpla.threat.tcc.TccCamp.tick(server);
                } catch (RuntimeException e) {
                    if (server.getTickCount() % 200 == 0) LOG.error("[CAMP] tick failed", e);
                }
            });
            com.bpla.threat.tcc.DebugTests.tick(server);
            Perf.section("concert", () -> {
                try {
                    com.bpla.threat.concert.Concert.tick(server);
                } catch (RuntimeException e) {
                    LOG.error("[CONCERT] tick failed", e);
                    com.bpla.threat.concert.Concert.stop("error");
                }
            });
            ModDiscs.tick(server);
            Perf.endTick();
        });
        ServerLifecycleEvents.SERVER_STARTED.register(server -> {
            BplaStats.load(server);
            Restore.load(server);
            com.bpla.threat.maidan.MaidanFar.load(server);
            com.bpla.threat.tcc.TccStore.load(server);
            com.bpla.threat.shelter.VillageShelters.load(server);
        });
        // мир уже сохранён (данные укрытий пишутся вместе с ним) — в одиночной игре не переносим их в другой мир
        ServerLifecycleEvents.SERVER_STOPPED.register(server -> com.bpla.threat.shelter.VillageShelters.clear());
        ServerLifecycleEvents.SERVER_STOPPING.register(server -> {
            BplaStats.save();
            // Restore и TccStore больше не пишут свои файлы здесь: их данные (BplaSavedData) запишет
            // штатное сохранение мира сразу после этого события — и при каждом автосохранении.
            com.bpla.threat.maidan.MaidanFar.beforeStop();
            com.bpla.threat.tcc.TccRaids.reset();
            com.bpla.threat.concert.Concert.reset();          // стоп концерта + сброс счётчиков дней
            ThreatManager.reset();
            BallisticManager.reset();
            AirDefense.reset();
            ShelterManager.reset();
            MaidanLife.reset();
        });
        ServerLifecycleEvents.SERVER_STOPPED.register(server -> {
            // мир уже сохранён — очищаем память, чтобы в одиночной игре данные не перетекли в другой мир
            Restore.clear();
            com.bpla.threat.maidan.MaidanFar.clear();
            com.bpla.threat.tcc.TccStore.clear();
            AirDefense.clearIndex();
        });
        AirDefense.registerIndex();
        // бус едет напрямик через лес: пассажир «задыхался» в каждом дереве на пути и терял здоровье
        ServerLivingEntityEvents.ALLOW_DAMAGE.register((entity, source, amount) ->
                !(entity.getVehicle() instanceof com.bpla.threat.entity.BusEntity && source.is(net.minecraft.world.damagesource.DamageTypes.IN_WALL)));
        ServerLivingEntityEvents.AFTER_DEATH.register((entity, source) -> {
            if (entity instanceof ServerPlayer p) {
                ThreatManager.onPlayerDeath(p);
                BallisticManager.onPlayerDeath(p);
                com.bpla.threat.tcc.TccRaids.onPlayerDeath(p);
                com.bpla.threat.tcc.TccCamp.onPlayerDeath(p);
                if (source.getEntity() instanceof DroneEntity || source.getEntity() instanceof MissileEntity
                        || source.getDirectEntity() instanceof DroneEntity || source.getDirectEntity() instanceof MissileEntity) {
                    BplaStats.player(p).deathsByDrone++;
                }
            }
        });
        net.fabricmc.fabric.api.networking.v1.ServerPlayConnectionEvents.DISCONNECT.register(
                (handler, server) -> com.bpla.threat.tcc.TccStore.onPlayerLeave(server));
        net.fabricmc.fabric.api.entity.event.v1.ServerPlayerEvents.AFTER_RESPAWN.register((oldPlayer, newPlayer, alive) -> {
            try {
                com.bpla.threat.tcc.TccCamp.onRespawn(newPlayer);
            } catch (Exception e) {
                LOG.error("camp respawn", e);
            }
        });
        net.fabricmc.fabric.api.event.lifecycle.v1.ServerChunkEvents.CHUNK_LOAD.register(com.bpla.threat.maidan.MaidanFar::onChunkLoad);
        net.fabricmc.fabric.api.event.player.UseBlockCallback.EVENT.register(com.bpla.threat.tcc.TccCamp::onUseBlock);
        net.fabricmc.fabric.api.event.player.UseEntityCallback.EVENT.register(
                (player, world, hand, entity, hit) -> com.bpla.threat.tcc.TccCamp.onUseEntity(player, world, hand, entity));
        net.fabricmc.fabric.api.event.player.UseEntityCallback.EVENT.register(
                (player, world, hand, entity, hit) -> com.bpla.threat.tcc.TccReturn.onUseEntity(player, world, hand, entity));
        CommandRegistrationCallback.EVENT.register((dispatcher, registryAccess, env) -> BplaCommands.register(dispatcher));

        if (java.nio.file.Files.exists(net.fabricmc.loader.api.FabricLoader.getInstance().getGameDir().resolve("bpla_selftest.flag")))
            com.bpla.threat.tcc.SelfTest.register();                                              // только CI
        LOG.info("BPLA Threat loaded");
    }
}
