package com.bpla.threat;

import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.object.builder.v1.entity.FabricDefaultAttributeRegistry;
import net.minecraft.resources.Identifier;
import net.minecraft.world.entity.monster.Creeper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class BplaThreat implements ModInitializer {
    public static final String MOD_ID = "bpla_threat";
    public static final Logger LOG = LoggerFactory.getLogger(MOD_ID);

    public static Identifier id(String path) {
        return Identifier.fromNamespaceAndPath(MOD_ID, path);
    }

    @Override
    public void onInitialize() {
        BplaConfig.load();
        ModSounds.init();
        ModEntities.init();
        FabricDefaultAttributeRegistry.register(ModEntities.DRONE, Creeper.createAttributes());

        ServerTickEvents.END_SERVER_TICK.register(ThreatManager::tick);
        ServerLifecycleEvents.SERVER_STOPPING.register(server -> ThreatManager.reset());
        CommandRegistrationCallback.EVENT.register((dispatcher, registryAccess, env) -> BplaCommands.register(dispatcher));

        LOG.info("BPLA Threat loaded");
    }
}
