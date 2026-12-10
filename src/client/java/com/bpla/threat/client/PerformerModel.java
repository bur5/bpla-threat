package com.bpla.threat.client;

import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.model.geom.PartPose;
import net.minecraft.client.model.geom.builders.CubeDeformation;
import net.minecraft.client.model.geom.builders.CubeListBuilder;
import net.minecraft.client.model.geom.builders.LayerDefinition;
import net.minecraft.client.model.geom.builders.MeshDefinition;
import net.minecraft.client.model.geom.builders.PartDefinition;
import net.minecraft.util.Mth;

/**
 * Артисты концерта: гуманоид (раскладка 64×128, PNG 128×256) + головные уборы дивы (геометрия — tools/performer_geom.py):
 * вінок с лентами, плюмаж с обручем, соняшник-ореол. Танцы — синхронно по доле номера (state.beat):
 * 0 руки вверх с покачиванием, 1 хлопки, 2 шаги с размахом рук (танцоры подпрыгивают), 3 диско, 4 поклон.
 */
public class PerformerModel extends HumanoidModel<PerformerRenderState> {
    private static final String[][] LOOK_PARTS = {
            {"wr_front", "wr_back", "wr_right", "wr_left", "wr_f1", "wr_f2", "wr_f3", "wr_f4", "wr_f5", "wr_rib1", "wr_rib2"},
            {"pl_c", "pl_l", "pl_r", "bd_front", "bd_back", "bd_side_r", "bd_side_l", "bd_gem"},
            {"sf_big", "sf_small"}};
    private final ModelPart[][] looks = new ModelPart[3][];

    public PerformerModel(ModelPart root) {
        super(root);
        for (int l = 0; l < 3; l++) {
            looks[l] = new ModelPart[LOOK_PARTS[l].length];
            for (int i = 0; i < LOOK_PARTS[l].length; i++) looks[l][i] = this.head.getChild(LOOK_PARTS[l][i]);
        }
    }

    public static LayerDefinition createBodyLayer() {
        MeshDefinition mesh = HumanoidModel.createMesh(CubeDeformation.NONE, 0.0f);
        PartDefinition head = mesh.getRoot().getChild("head");
        head.addOrReplaceChild("wr_front", CubeListBuilder.create().texOffs(0, 64).addBox(-5f, -9f, -5f, 10f, 2f, 1f),
                PartPose.offsetAndRotation(0f, 0f, 0f, 0f, 0f, 0f));
        head.addOrReplaceChild("wr_back", CubeListBuilder.create().texOffs(0, 68).addBox(-5f, -9f, 4f, 10f, 2f, 1f),
                PartPose.offsetAndRotation(0f, 0f, 0f, 0f, 0f, 0f));
        head.addOrReplaceChild("wr_right", CubeListBuilder.create().texOffs(24, 64).addBox(-5f, -9f, -4f, 1f, 2f, 8f),
                PartPose.offsetAndRotation(0f, 0f, 0f, 0f, 0f, 0f));
        head.addOrReplaceChild("wr_left", CubeListBuilder.create().texOffs(24, 64).addBox(4f, -9f, -4f, 1f, 2f, 8f),
                PartPose.offsetAndRotation(0f, 0f, 0f, 0f, 0f, 0f));
        head.addOrReplaceChild("wr_f1", CubeListBuilder.create().texOffs(44, 64).addBox(-4.5f, -10.5f, -5.5f, 2f, 2f, 2f),
                PartPose.offsetAndRotation(0f, 0f, 0f, 0f, 0f, 0f));
        head.addOrReplaceChild("wr_f2", CubeListBuilder.create().texOffs(44, 68).addBox(-1f, -11f, -5.5f, 2f, 2f, 2f),
                PartPose.offsetAndRotation(0f, 0f, 0f, 0f, 0f, 0f));
        head.addOrReplaceChild("wr_f3", CubeListBuilder.create().texOffs(44, 72).addBox(2.5f, -10.5f, -5.5f, 2f, 2f, 2f),
                PartPose.offsetAndRotation(0f, 0f, 0f, 0f, 0f, 0f));
        head.addOrReplaceChild("wr_f4", CubeListBuilder.create().texOffs(44, 76).addBox(-5.5f, -10.5f, -1f, 2f, 2f, 2f),
                PartPose.offsetAndRotation(0f, 0f, 0f, 0f, 0f, 0f));
        head.addOrReplaceChild("wr_f5", CubeListBuilder.create().texOffs(44, 80).addBox(3.5f, -10.5f, -1f, 2f, 2f, 2f),
                PartPose.offsetAndRotation(0f, 0f, 0f, 0f, 0f, 0f));
        head.addOrReplaceChild("wr_rib1", CubeListBuilder.create().texOffs(54, 64).addBox(-3f, -8f, 5.1f, 2f, 14f, 0f),
                PartPose.offsetAndRotation(0f, 0f, 0f, 0.12f, 0f, 0f));
        head.addOrReplaceChild("wr_rib2", CubeListBuilder.create().texOffs(58, 64).addBox(1f, -8f, 5.1f, 2f, 16f, 0f),
                PartPose.offsetAndRotation(0f, 0f, 0f, 0.18f, 0f, 0f));
        head.addOrReplaceChild("pl_c", CubeListBuilder.create().texOffs(0, 84).addBox(-2f, -13f, 0f, 4f, 13f, 0f),
                PartPose.offsetAndRotation(0f, -8f, -1f, -0.15f, 0f, 0f));
        head.addOrReplaceChild("pl_l", CubeListBuilder.create().texOffs(8, 84).addBox(-1.5f, -11f, 0f, 3f, 11f, 0f),
                PartPose.offsetAndRotation(-2.5f, -8f, -0.5f, -0.1f, 0f, -0.45f));
        head.addOrReplaceChild("pl_r", CubeListBuilder.create().texOffs(14, 84).addBox(-1.5f, -11f, 0f, 3f, 11f, 0f),
                PartPose.offsetAndRotation(2.5f, -8f, -0.5f, -0.1f, 0f, 0.45f));
        head.addOrReplaceChild("bd_front", CubeListBuilder.create().texOffs(20, 84).addBox(-4.5f, -8.6f, -4.6f, 9f, 1f, 1f),
                PartPose.offsetAndRotation(0f, 0f, 0f, 0f, 0f, 0f));
        head.addOrReplaceChild("bd_back", CubeListBuilder.create().texOffs(20, 87).addBox(-4.5f, -8.6f, 3.6f, 9f, 1f, 1f),
                PartPose.offsetAndRotation(0f, 0f, 0f, 0f, 0f, 0f));
        head.addOrReplaceChild("bd_side_r", CubeListBuilder.create().texOffs(40, 84).addBox(-4.6f, -8.6f, -3.6f, 1f, 1f, 7f),
                PartPose.offsetAndRotation(0f, 0f, 0f, 0f, 0f, 0f));
        head.addOrReplaceChild("bd_side_l", CubeListBuilder.create().texOffs(40, 84).addBox(3.6f, -8.6f, -3.6f, 1f, 1f, 7f),
                PartPose.offsetAndRotation(0f, 0f, 0f, 0f, 0f, 0f));
        head.addOrReplaceChild("bd_gem", CubeListBuilder.create().texOffs(56, 84).addBox(-1f, -10f, -5.2f, 2f, 2f, 1f),
                PartPose.offsetAndRotation(0f, 0f, 0f, 0f, 0f, 0f));
        head.addOrReplaceChild("sf_big", CubeListBuilder.create().texOffs(0, 100).addBox(-8f, -18f, 0f, 16f, 16f, 0f),
                PartPose.offsetAndRotation(0f, 0f, 4.6f, 0f, 0f, 0f));
        head.addOrReplaceChild("sf_small", CubeListBuilder.create().texOffs(32, 100).addBox(-2.5f, -2.5f, 0f, 5f, 5f, 0f),
                PartPose.offsetAndRotation(-4.2f, -6.5f, -2f, 0f, -1.5708f, 0f));
        return LayerDefinition.create(mesh, 64, 128);
    }

    @Override
    public void setupAnim(PerformerRenderState s) {
        super.setupAnim(s);
        for (int l = 0; l < 3; l++) for (ModelPart p : looks[l]) p.visible = s.role == 0 && s.look == l;
        if (!s.dancing) {
            if (s.role == 0) holdMic();
            return;
        }
        float b = s.beat;
        float ph = b * Mth.PI;
        float sn = Mth.sin(ph), ab = Mth.abs(sn);
        switch (s.move) {
            case 0 -> {                                   // руки вверх, покачивание
                float sw = 0.3f + 0.22f * Mth.sin(ph * 0.5f);
                rightArm.xRot = -2.9f; rightArm.zRot = sw;
                leftArm.xRot = -2.9f; leftArm.zRot = -sw;
                rightLeg.zRot = 0.06f * Mth.sin(ph * 0.5f); leftLeg.zRot = rightLeg.zRot;
                head.zRot = 0.1f * Mth.sin(ph * 0.5f);
            }
            case 1 -> {                                   // хлопки на долю
                float c = 1f - ab;
                rightArm.xRot = -1.45f; leftArm.xRot = -1.45f;
                rightArm.yRot = -0.1f - 0.4f * c; leftArm.yRot = 0.1f + 0.4f * c;
                rightLeg.xRot = 0.12f * sn; leftLeg.xRot = -0.12f * sn;
            }
            case 2 -> {                                   // шаги с размахом рук
                rightLeg.xRot = 0.55f * sn; leftLeg.xRot = -0.55f * sn;
                rightArm.xRot = -0.35f - 0.85f * sn; leftArm.xRot = -0.35f + 0.85f * sn;
                rightArm.zRot = 0.18f; leftArm.zRot = -0.18f;
            }
            case 3 -> {                                   // диско: рука вверх по диагонали, смена на каждую долю
                boolean even = ((int) Math.floor(b)) % 2 == 0;
                ModelPart up = even ? rightArm : leftArm, hip = even ? leftArm : rightArm;
                float side = even ? 1f : -1f;
                up.xRot = -2.5f; up.zRot = 0.65f * side;
                hip.xRot = -0.25f; hip.zRot = -0.55f * side;
                rightLeg.zRot = 0.1f * side; leftLeg.zRot = 0.1f * side;
                head.zRot = 0.12f * side;
            }
            default -> {                                  // поклон
                head.xRot = 0.65f;
                rightArm.xRot = -0.55f; leftArm.xRot = -0.55f;
                rightArm.zRot = 0.1f; leftArm.zRot = -0.1f;
            }
        }
        if (s.move != 4) head.xRot = 0.14f * ab;           // кивок в такт
        if (s.role == 0) {
            holdMic();
            if (s.move == 1) {                            // дива не хлопает — машет свободной рукой
                leftArm.xRot = -2.6f; leftArm.yRot = 0f; leftArm.zRot = -0.3f - 0.3f * sn;
            }
        }
    }

    /** Микрофон у рта. */
    private void holdMic() {
        rightArm.xRot = -1.9f;
        rightArm.yRot = -0.5f;
        rightArm.zRot = 0f;
    }
}
