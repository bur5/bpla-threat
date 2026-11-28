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

    /** Тело человека с руками (видны флаг, щит, Молотов), голова и нос — как у жителя. */
    private static LayerDefinition protesterLayer() {
        net.minecraft.client.model.geom.builders.MeshDefinition mesh = HumanoidModel.createMesh(CubeDeformation.NONE, 0.0f);
        net.minecraft.client.model.geom.builders.PartDefinition root = mesh.getRoot();
        net.minecraft.client.model.geom.builders.PartDefinition head = root.addOrReplaceChild("head",
                net.minecraft.client.model.geom.builders.CubeListBuilder.create().texOffs(0, 32).addBox(-4.0f, -10.0f, -4.0f, 8.0f, 10.0f, 8.0f),
                net.minecraft.client.model.geom.PartPose.ZERO);
        head.addOrReplaceChild("hat",
                net.minecraft.client.model.geom.builders.CubeListBuilder.create().texOffs(32, 40).addBox(-4.0f, -10.0f, -4.0f, 8.0f, 10.0f, 8.0f, new CubeDeformation(0.5f)),
                net.minecraft.client.model.geom.PartPose.ZERO);
        head.addOrReplaceChild("nose",
                net.minecraft.client.model.geom.builders.CubeListBuilder.create().texOffs(32, 32).addBox(-1.0f, -1.0f, -6.0f, 2.0f, 4.0f, 2.0f),
                net.minecraft.client.model.geom.PartPose.offset(0.0f, -2.0f, 0.0f));
        return LayerDefinition.create(mesh, 64, 64);
    }

    @Override
    public void onInitializeClient() {
        ModelLayerRegistry.registerModelLayer(DRONE_LAYER, DroneModel::createBodyLayer);
        ModelLayerRegistry.registerModelLayer(MISSILE_LAYER, MissileModel::createBodyLayer);
        ModelLayerRegistry.registerModelLayer(PROTESTER_LAYER, BplaThreatClient::protesterLayer);
        EntityRendererRegistry.register(ModEntities.DRONE, DroneRenderer::new);
        EntityRendererRegistry.register(ModEntities.MISSILE, MissileRenderer::new);
        EntityRendererRegistry.register(ModEntities.PROTESTER, ProtesterRenderer::new);
        EntityRendererRegistry.register(ModEntities.MOLOTOV, net.minecraft.client.renderer.entity.ThrownItemRenderer::new);
    }
}
