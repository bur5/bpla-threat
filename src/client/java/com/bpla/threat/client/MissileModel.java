package com.bpla.threat.client;

import net.minecraft.client.model.EntityModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.model.geom.PartPose;
import net.minecraft.client.model.geom.builders.CubeListBuilder;
import net.minecraft.client.model.geom.builders.LayerDefinition;
import net.minecraft.client.model.geom.builders.MeshDefinition;
import net.minecraft.client.model.geom.builders.PartDefinition;
import net.minecraft.client.renderer.entity.state.LivingEntityRenderState;

/** Баллистическая ракета (сгенерировано tools/gen_missile.py): головной обтекатель, отсеки с поясами, рули, стабилизаторы, сопло. Нос внизу. */
public class MissileModel extends EntityModel<LivingEntityRenderState> {
    public MissileModel(ModelPart root) {
        super(root);
    }

    public static LayerDefinition createBodyLayer() {
        MeshDefinition mesh = new MeshDefinition();
        PartDefinition root = mesh.getRoot();
        root.addOrReplaceChild("body", CubeListBuilder.create()
                        /* tip */ .texOffs(0, 0).addBox(-0.5f, -2f, -0.5f, 1f, 2f, 1f)
                        /* nose1 */ .texOffs(4, 0).addBox(-1f, -5f, -1f, 2f, 3f, 2f)
                        /* nose2 */ .texOffs(12, 0).addBox(-1.5f, -9f, -1.5f, 3f, 4f, 3f)
                        /* nose3 */ .texOffs(24, 0).addBox(-2f, -13f, -2f, 4f, 4f, 4f)
                        /* nose4 */ .texOffs(40, 0).addBox(-2.5f, -17f, -2.5f, 5f, 4f, 5f)
                        /* ring1 */ .texOffs(60, 0).addBox(-3.25f, -18f, -3.25f, 6.5f, 1f, 6.5f)
                        /* body1 */ .texOffs(88, 0).addBox(-3f, -34f, -3f, 6f, 16f, 6f)
                        /* ring2 */ .texOffs(0, 22).addBox(-3.25f, -35f, -3.25f, 6.5f, 1f, 6.5f)
                        /* body2 */ .texOffs(28, 22).addBox(-3f, -52f, -3f, 6f, 17f, 6f)
                        /* ring3 */ .texOffs(52, 22).addBox(-3.25f, -53f, -3.25f, 6.5f, 1f, 6.5f)
                        /* tail */ .texOffs(80, 22).addBox(-3f, -62f, -3f, 6f, 9f, 6f)
                        /* nozzle */ .texOffs(104, 22).addBox(-2f, -65f, -2f, 4f, 3f, 4f)
                        /* canA */ .texOffs(0, 45).addBox(-6f, -24f, -0.5f, 12f, 3f, 1f)
                        /* canB */ .texOffs(26, 45).addBox(-0.5f, -24f, -6f, 1f, 3f, 12f)
                        /* finA */ .texOffs(52, 45).addBox(-9f, -63f, -0.5f, 18f, 10f, 1f)
                        /* finB */ .texOffs(90, 45).addBox(-0.5f, -63f, -9f, 1f, 10f, 18f),
                PartPose.offset(0f, 24f, 0f));
        return LayerDefinition.create(mesh, 128, 128);
    }
}
