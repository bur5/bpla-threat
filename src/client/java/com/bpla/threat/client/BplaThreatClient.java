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
    public static final ModelLayerLocation TCC_LAYER = new ModelLayerLocation(BplaThreat.id("tcc"), "main");
    public static final ModelLayerLocation BUS_LAYER = new ModelLayerLocation(BplaThreat.id("bus"), "main");
    public static final ModelLayerLocation PERFORMER_LAYER = new ModelLayerLocation(BplaThreat.id("performer"), "main");

    @Override
    public void onInitializeClient() {
        ModelLayerRegistry.registerModelLayer(DRONE_LAYER, DroneModel::createBodyLayer);
        ModelLayerRegistry.registerModelLayer(MISSILE_LAYER, MissileModel::createBodyLayer);
        ModelLayerRegistry.registerModelLayer(PROTESTER_LAYER,
                () -> LayerDefinition.create(HumanoidModel.createMesh(CubeDeformation.NONE, 0.0f), 64, 64));
        // раскладка 64×64, а PNG 128×128 — двойное разрешение скина
        ModelLayerRegistry.registerModelLayer(TCC_LAYER,
                () -> LayerDefinition.create(HumanoidModel.createMesh(CubeDeformation.NONE, 0.0f), 64, 64));
        ModelLayerRegistry.registerModelLayer(BUS_LAYER, BusModel::createBodyLayer);
        ModelLayerRegistry.registerModelLayer(PERFORMER_LAYER, PerformerModel::createBodyLayer);
        EntityRendererRegistry.register(ModEntities.DRONE, DroneRenderer::new);
        EntityRendererRegistry.register(ModEntities.MISSILE, MissileRenderer::new);
        EntityRendererRegistry.register(ModEntities.PROTESTER, ProtesterRenderer::new);
        EntityRendererRegistry.register(ModEntities.MOLOTOV, net.minecraft.client.renderer.entity.ThrownItemRenderer::new);
        EntityRendererRegistry.register(ModEntities.TCC, TccRenderer::new);
        EntityRendererRegistry.register(ModEntities.BUS, BusRenderer::new);
        EntityRendererRegistry.register(ModEntities.PERFORMER, PerformerRenderer::new);
    }
}
