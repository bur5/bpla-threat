package com.bpla.threat.client;

import net.minecraft.client.model.EntityModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.model.geom.PartPose;
import net.minecraft.client.model.geom.builders.CubeListBuilder;
import net.minecraft.client.model.geom.builders.LayerDefinition;
import net.minecraft.client.model.geom.builders.MeshDefinition;
import net.minecraft.client.model.geom.builders.PartDefinition;
import net.minecraft.client.renderer.entity.state.LivingEntityRenderState;

/** Баллистическая ракета: корпус, головная часть внизу (летит вниз), стабилизаторы сверху. */
public class MissileModel extends EntityModel<LivingEntityRenderState> {
    public MissileModel(ModelPart root) {
        super(root);
    }

    public static LayerDefinition createBodyLayer() {
        MeshDefinition mesh = new MeshDefinition();
        PartDefinition root = mesh.getRoot();
        root.addOrReplaceChild("body", CubeListBuilder.create()
                        .texOffs(0, 0).addBox(-1.5f, -4f, -1.5f, 3, 4, 3)        // головная часть
                        .texOffs(12, 0).addBox(-2.5f, -34f, -2.5f, 5, 30, 5)     // корпус
                        .texOffs(0, 36).addBox(-6f, -34f, -0.5f, 12, 7, 1)       // стабилизаторы
                        .texOffs(26, 36).addBox(-0.5f, -34f, -6f, 1, 7, 12),
                PartPose.offset(0f, 24f, 0f));
        return LayerDefinition.create(mesh, 64, 64);
    }
}
