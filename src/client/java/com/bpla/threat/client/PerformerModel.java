package com.bpla.threat.client;

import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.model.geom.builders.LayerDefinition;
import net.minecraft.util.Mth;

/**
 * Артисты концерта: скин игрока 64×64 (PNG 128×256, сетка — {@link PerformerMesh}, генерируется tools/diva_custom.py).
 * У дивы на голове объёмная звезда «star» из присланного рисунка; у танцоров она скрыта.
 * Танцы — синхронно по доле номера (state.beat):
 * 0 руки вверх с покачиванием, 1 хлопки, 2 шаги с размахом рук, 3 диско, 4 поклон.
 */
public class PerformerModel extends HumanoidModel<PerformerRenderState> {
    private final ModelPart star;

    public PerformerModel(ModelPart root) {
        super(root);
        this.star = this.head.getChild("star");
    }

    public static LayerDefinition createBodyLayer() {
        return PerformerMesh.createBodyLayer();
    }

    @Override
    public void setupAnim(PerformerRenderState s) {
        super.setupAnim(s);
        star.visible = s.role == 0;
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
