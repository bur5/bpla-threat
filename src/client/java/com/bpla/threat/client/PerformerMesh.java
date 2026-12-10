package com.bpla.threat.client;

import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.model.geom.PartPose;
import net.minecraft.client.model.geom.builders.CubeDeformation;
import net.minecraft.client.model.geom.builders.CubeListBuilder;
import net.minecraft.client.model.geom.builders.LayerDefinition;
import net.minecraft.client.model.geom.builders.MeshDefinition;
import net.minecraft.client.model.geom.builders.PartDefinition;

/**
 * СГЕНЕРИРОВАНО tools/diva_custom.py — не править руками.
 * Раскладка скина игрока 64×64 (руки classic, второй слой: шапка, куртка, рукава, штанины),
 * PNG 128×256: сверху скин, снизу атлас граней головного убора «star» (37 брусьев, положение: center).
 */
public final class PerformerMesh {
    private PerformerMesh() {
    }

    public static LayerDefinition createBodyLayer() {
        MeshDefinition mesh = HumanoidModel.createMesh(CubeDeformation.NONE, 0.0f);
        PartDefinition root = mesh.getRoot();
        CubeDeformation hat = new CubeDeformation(0.5f), layer = new CubeDeformation(0.25f);
        PartDefinition head = root.addOrReplaceChild("head", CubeListBuilder.create().texOffs(0, 0).addBox(-4f, -8f, -4f, 8f, 8f, 8f), PartPose.ZERO);
        head.addOrReplaceChild("hat", CubeListBuilder.create().texOffs(32, 0).addBox(-4f, -8f, -4f, 8f, 8f, 8f, hat), PartPose.ZERO);
        PartDefinition body = root.addOrReplaceChild("body", CubeListBuilder.create().texOffs(16, 16).addBox(-4f, 0f, -2f, 8f, 12f, 4f), PartPose.ZERO);
        body.addOrReplaceChild("jacket", CubeListBuilder.create().texOffs(16, 32).addBox(-4f, 0f, -2f, 8f, 12f, 4f, layer), PartPose.ZERO);
        PartDefinition ra = root.addOrReplaceChild("right_arm", CubeListBuilder.create().texOffs(40, 16).addBox(-3f, -2f, -2f, 4f, 12f, 4f), PartPose.offset(-5f, 2f, 0f));
        ra.addOrReplaceChild("right_sleeve", CubeListBuilder.create().texOffs(40, 32).addBox(-3f, -2f, -2f, 4f, 12f, 4f, layer), PartPose.ZERO);
        PartDefinition la = root.addOrReplaceChild("left_arm", CubeListBuilder.create().texOffs(32, 48).addBox(-1f, -2f, -2f, 4f, 12f, 4f), PartPose.offset(5f, 2f, 0f));
        la.addOrReplaceChild("left_sleeve", CubeListBuilder.create().texOffs(48, 48).addBox(-1f, -2f, -2f, 4f, 12f, 4f, layer), PartPose.ZERO);
        PartDefinition rl = root.addOrReplaceChild("right_leg", CubeListBuilder.create().texOffs(0, 16).addBox(-2f, 0f, -2f, 4f, 12f, 4f), PartPose.offset(-1.9f, 12f, 0f));
        rl.addOrReplaceChild("right_pants", CubeListBuilder.create().texOffs(0, 32).addBox(-2f, 0f, -2f, 4f, 12f, 4f, layer), PartPose.ZERO);
        PartDefinition ll = root.addOrReplaceChild("left_leg", CubeListBuilder.create().texOffs(16, 48).addBox(-2f, 0f, -2f, 4f, 12f, 4f), PartPose.offset(1.9f, 12f, 0f));
        ll.addOrReplaceChild("left_pants", CubeListBuilder.create().texOffs(0, 48).addBox(-2f, 0f, -2f, 4f, 12f, 4f, layer), PartPose.ZERO);
        head.addOrReplaceChild("star", CubeListBuilder.create()
                .texOffs(0, 64).addBox(0f, -23.5f, -0.75f, 0.5f, 0.5f, 1.5f)
                .texOffs(4, 64).addBox(0f, -23f, -0.75f, 0.5f, 0.5f, 1.5f)
                .texOffs(8, 64).addBox(-0.5f, -22.5f, -0.75f, 1.5f, 0.5f, 1.5f)
                .texOffs(14, 64).addBox(-0.5f, -22f, -0.75f, 1.5f, 0.5f, 1.5f)
                .texOffs(20, 64).addBox(-0.5f, -21.5f, -0.75f, 1.5f, 0.5f, 1.5f)
                .texOffs(26, 64).addBox(-0.5f, -21f, -0.75f, 2f, 0.5f, 1.5f)
                .texOffs(33, 64).addBox(-1f, -20.5f, -0.75f, 2.5f, 0.5f, 1.5f)
                .texOffs(41, 64).addBox(-1f, -20f, -0.75f, 2.5f, 0.5f, 1.5f)
                .texOffs(49, 64).addBox(-1f, -19.5f, -0.75f, 2.5f, 0.5f, 1.5f)
                .texOffs(0, 66).addBox(-1.5f, -19f, -0.75f, 3.5f, 0.5f, 1.5f)
                .texOffs(10, 66).addBox(-7f, -18.5f, -0.75f, 14.5f, 0.5f, 1.5f)
                .texOffs(0, 68).addBox(-6.5f, -18f, -0.75f, 13.5f, 0.5f, 1.5f)
                .texOffs(30, 68).addBox(-6f, -17.5f, -0.75f, 12.5f, 0.5f, 1.5f)
                .texOffs(0, 70).addBox(-5.5f, -17f, -0.75f, 11.5f, 0.5f, 1.5f)
                .texOffs(26, 70).addBox(-4.5f, -16.5f, -0.75f, 10f, 0.5f, 1.5f)
                .texOffs(0, 72).addBox(-4f, -16f, -0.75f, 8.5f, 0.5f, 1.5f)
                .texOffs(20, 72).addBox(-3.5f, -15.5f, -0.75f, 7.5f, 0.5f, 1.5f)
                .texOffs(38, 72).addBox(-3f, -15f, -0.75f, 6.5f, 0.5f, 1.5f)
                .texOffs(0, 74).addBox(-3f, -14.5f, -0.75f, 6.5f, 0.5f, 1.5f)
                .texOffs(16, 74).addBox(-3.5f, -14f, -0.75f, 7.5f, 0.5f, 1.5f)
                .texOffs(34, 74).addBox(-3.5f, -13.5f, -0.75f, 7.5f, 0.5f, 1.5f)
                .texOffs(0, 76).addBox(-3.5f, -13f, -0.75f, 7.5f, 0.5f, 1.5f)
                .texOffs(18, 76).addBox(-3.5f, -12.5f, -0.75f, 8f, 0.5f, 1.5f)
                .texOffs(37, 76).addBox(-4f, -12f, -0.75f, 8.5f, 0.5f, 1.5f)
                .texOffs(0, 78).addBox(-4f, -11.5f, -0.75f, 8.5f, 0.5f, 1.5f)
                .texOffs(20, 78).addBox(-4f, -11f, -0.75f, 1.5f, 0.5f, 1.5f)
                .texOffs(26, 78).addBox(-2f, -11f, -0.75f, 4.5f, 0.5f, 1.5f)
                .texOffs(38, 78).addBox(3f, -11f, -0.75f, 1.5f, 0.5f, 1.5f)
                .texOffs(44, 78).addBox(-4.5f, -10.5f, -0.75f, 1.5f, 0.5f, 1.5f)
                .texOffs(50, 78).addBox(-2f, -10.5f, -0.75f, 4.5f, 0.5f, 1.5f)
                .texOffs(0, 80).addBox(3.5f, -10.5f, -0.75f, 1.5f, 0.5f, 1.5f)
                .texOffs(6, 80).addBox(-4.5f, -10f, -0.75f, 0.5f, 0.5f, 1.5f)
                .texOffs(10, 80).addBox(-2.5f, -10f, -0.75f, 5.5f, 0.5f, 1.5f)
                .texOffs(24, 80).addBox(4.5f, -10f, -0.75f, 0.5f, 0.5f, 1.5f)
                .texOffs(28, 80).addBox(-2.5f, -9.5f, -0.75f, 5.5f, 0.5f, 1.5f)
                .texOffs(42, 80).addBox(-3f, -9f, -0.75f, 6.5f, 0.5f, 1.5f)
                .texOffs(0, 82).addBox(-3f, -8.5f, -0.75f, 6.5f, 0.5f, 1.5f), PartPose.ZERO);
        return LayerDefinition.create(mesh, 64, 128);
    }
}
