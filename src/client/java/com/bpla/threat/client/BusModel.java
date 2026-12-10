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
 * Тёмно-синий микроавтобус в духе VW Transporter. Код сгенерирован из tools/bus_geom.py
 * (там же — текстура 512×256 и предпросмотр tools/modelview.py). Перед — к −Z, земля на y=24.
 * Короткий наклонный капот и лобовое стекло — повёрнутые панели; боковые окна кабины — ступеньки под стеклом.
 * Внутри — приборная панель, сиденья, пол и обшивка потолка (видно, когда сидишь в бусе).
 */
public class BusModel extends EntityModel<LivingEntityRenderState> {
    public BusModel(ModelPart root) {
        super(root);
    }

    public static LayerDefinition createBodyLayer() {
        MeshDefinition mesh = new MeshDefinition();
        PartDefinition root = mesh.getRoot();
        root.addOrReplaceChild("body", CubeListBuilder.create()
                        /* lower */ .texOffs(0, 0).addBox(-15f, 5f, -31f, 30f, 15f, 71f)
                        /* upper */ .texOffs(0, 87).addBox(-15f, -10f, -18f, 30f, 15f, 58f)
                        /* nose */ .texOffs(0, 161).addBox(-15f, 9f, -38f, 30f, 11f, 7f)
                        /* s1 */ .texOffs(158, 161).addBox(-15f, 2f, -28f, 30f, 3f, 10f)
                        /* s2 */ .texOffs(102, 181).addBox(-15f, -1f, -25f, 30f, 3f, 7f)
                        /* s3 */ .texOffs(102, 192).addBox(-15f, -5f, -22f, 30f, 4f, 4f)
                        /* s4 */ .texOffs(178, 181).addBox(-15f, -7f, -20f, 30f, 2f, 2f)
                        /* wfr */ .texOffs(178, 113).addBox(-15.5f, 12f, -30f, 4f, 12f, 12f)
                        /* wfl */ .texOffs(178, 113).addBox(11.5f, 12f, -30f, 4f, 12f, 12f)
                        /* wrr */ .texOffs(178, 113).addBox(-15.5f, 12f, 18f, 4f, 12f, 12f)
                        /* wrl */ .texOffs(178, 113).addBox(11.5f, 12f, 18f, 4f, 12f, 12f)
                        /* bumpf */ .texOffs(178, 95).addBox(-15.5f, 15f, -40f, 31f, 6f, 3f)
                        /* bumpr */ .texOffs(178, 105).addBox(-15.5f, 16f, 39f, 31f, 5f, 2f)
                        /* mirr */ .texOffs(178, 87).addBox(-18f, -1f, -29f, 3f, 4f, 2f)
                        /* mirl */ .texOffs(178, 87).addBox(15f, -1f, -29f, 3f, 4f, 2f)
                        /* dash */ .texOffs(178, 139).addBox(-14f, 5f, -31f, 28f, 5f, 3f)
                        /* seatd */ .texOffs(256, 132).addBox(3f, 14f, -25f, 10f, 2f, 8f)
                        /* seatdb */ .texOffs(256, 132).addBox(3f, 2f, -17f, 10f, 12f, 2f)
                        /* seatp */ .texOffs(256, 132).addBox(-13f, 14f, -25f, 12f, 2f, 8f)
                        /* seatpb */ .texOffs(256, 132).addBox(-13f, 2f, -17f, 12f, 12f, 2f)
                        /* bench2 */ .texOffs(256, 132).addBox(-14f, 14f, -6f, 28f, 2f, 8f)
                        /* back2 */ .texOffs(256, 132).addBox(-14f, 3f, 2f, 28f, 11f, 2f)
                        /* bench3 */ .texOffs(256, 132).addBox(-14f, 14f, 10f, 28f, 2f, 8f)
                        /* back3 */ .texOffs(256, 132).addBox(-14f, 3f, 18f, 28f, 11f, 2f)
                        /* floor */ .texOffs(256, 0).addBox(-14f, 19.4f, -30f, 28f, 0f, 69f)
                        /* ceil */ .texOffs(256, 72).addBox(-14f, -9.4f, -17f, 28f, 0f, 56f),
                PartPose.ZERO);
        root.addOrReplaceChild("hood", CubeListBuilder.create().texOffs(78, 161).addBox(-15f, 0f, 0f, 30f, 4f, 8f),
                PartPose.offsetAndRotation(0f, 9f, -38f, 0.5191f, 0f, 0f));
        root.addOrReplaceChild("ws", CubeListBuilder.create().texOffs(0, 181).addBox(-15f, 0f, 0f, 30f, 3f, 20f),
                PartPose.offsetAndRotation(0f, 5f, -31f, 0.8567f, 0f, 0f));
        return LayerDefinition.create(mesh, 512, 256);
    }
}
