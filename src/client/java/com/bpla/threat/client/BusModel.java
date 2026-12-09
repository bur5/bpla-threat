package com.bpla.threat.client;

import net.minecraft.client.model.EntityModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.model.geom.PartPose;
import net.minecraft.client.model.geom.builders.CubeListBuilder;
import net.minecraft.client.model.geom.builders.LayerDefinition;
import net.minecraft.client.model.geom.builders.MeshDefinition;
import net.minecraft.client.model.geom.builders.PartDefinition;
import net.minecraft.client.renderer.entity.state.LivingEntityRenderState;

/**
 * Белый микроавтобус (текстура — tools/gen_tcc_textures.py, раскладка совпадает с размерами кубов):
 * кузов 2×2,25×5,5 блока, капот, четыре колеса, бамперы и зеркала. Перед — к −Z (как лицо у мобов).
 */
public class BusModel extends EntityModel<LivingEntityRenderState> {
    public BusModel(ModelPart root) {
        super(root);
    }

    public static LayerDefinition createBodyLayer() {
        MeshDefinition mesh = new MeshDefinition();
        PartDefinition root = mesh.getRoot();
        root.addOrReplaceChild("body", CubeListBuilder.create()
                        /* кузов */ .texOffs(0, 0).addBox(-16f, -42f, -36f, 32f, 36f, 88f)
                        /* капот */ .texOffs(0, 126).addBox(-16f, -22f, -46f, 32f, 16f, 10f)
                        /* колёса */ .texOffs(0, 154).addBox(-17f, -12f, -33f, 4f, 12f, 12f)
                        .texOffs(0, 154).addBox(13f, -12f, -33f, 4f, 12f, 12f)
                        .texOffs(0, 154).addBox(-17f, -12f, 33f, 4f, 12f, 12f)
                        .texOffs(0, 154).addBox(13f, -12f, 33f, 4f, 12f, 12f)
                        /* бамперы */ .texOffs(40, 154).addBox(-17f, -10f, -49f, 34f, 4f, 3f)
                        .texOffs(40, 164).addBox(-17f, -9f, 52f, 34f, 4f, 2f)
                        /* зеркала */ .texOffs(120, 154).addBox(-19f, -30f, -36f, 3f, 4f, 2f)
                        .texOffs(120, 154).addBox(16f, -30f, -36f, 3f, 4f, 2f),
                PartPose.offset(0f, 24f, 0f));
        return LayerDefinition.create(mesh, 256, 256);
    }
}
