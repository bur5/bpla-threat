package com.bpla.threat.client;

import com.bpla.threat.BplaThreat;
import com.bpla.threat.ModEntities;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.rendering.v1.EntityRendererRegistry;
import net.fabricmc.fabric.api.client.rendering.v1.ModelLayerRegistry;
import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.model.geom.ModelLayerLocation;
import net.minecraft.client.model.geom.builders.CubeDeformation;
import net.minecraft.client.model.geom.builders.LayerDefinition;

public class BplaThreatClient implements ClientModInitializer {
    public static final ModelLayerLocation DRONE_LAYER = new ModelLayerLocation(BplaThreat.id("drone"), "main");
    public static final ModelLayerLocation MISSILE_LAYER = new ModelLayerLocation(BplaThreat.id("missile"), "main");
    public static final ModelLayerLocation PROTESTER_LAYER = new ModelLayerLocation(BplaThreat.id("protester"), "main");

    @Override
    public void onInitializeClient() {
        ModelLayerRegistry.registerModelLayer(DRONE_LAYER, DroneModel::createBodyLayer);
        ModelLayerRegistry.registerModelLayer(MISSILE_LAYER, MissileModel::createBodyLayer);
        ModelLayerRegistry.registerModelLayer(PROTESTER_LAYER,
                () -> LayerDefinition.create(HumanoidModel.createMesh(CubeDeformation.NONE, 0.0f), 64, 64));
        EntityRendererRegistry.register(ModEntities.DRONE, DroneRenderer::new);
        EntityRendererRegistry.register(ModEntities.MISSILE, MissileRenderer::new);
        EntityRendererRegistry.register(ModEntities.PROTESTER, ProtesterRenderer::new);
        EntityRendererRegistry.register(ModEntities.MOLOTOV, net.minecraft.client.renderer.entity.ThrownItemRenderer::new);
    }
}
