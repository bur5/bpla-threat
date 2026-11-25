package com.bpla.threat.client;

import com.bpla.threat.BplaThreat;
import com.bpla.threat.ModEntities;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.rendering.v1.EntityModelLayerRegistry;
import net.fabricmc.fabric.api.client.rendering.v1.EntityRendererRegistry;
import net.minecraft.client.model.geom.ModelLayerLocation;

public class BplaThreatClient implements ClientModInitializer {
    public static final ModelLayerLocation DRONE_LAYER = new ModelLayerLocation(BplaThreat.id("drone"), "main");

    @Override
    public void onInitializeClient() {
        EntityModelLayerRegistry.registerModelLayer(DRONE_LAYER, DroneModel::createBodyLayer);
        EntityRendererRegistry.register(ModEntities.DRONE, DroneRenderer::new);
    }
}
