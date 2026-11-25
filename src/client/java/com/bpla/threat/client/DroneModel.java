package com.bpla.threat.client;

import net.minecraft.client.model.EntityModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.model.geom.PartPose;
import net.minecraft.client.model.geom.builders.CubeListBuilder;
import net.minecraft.client.model.geom.builders.LayerDefinition;
import net.minecraft.client.model.geom.builders.MeshDefinition;
import net.minecraft.client.model.geom.builders.PartDefinition;
import net.minecraft.util.Mth;

/**
 * Блочный барражирующий дрон: дельтакрыл, кили на концах крыла, толкающий винт сзади.
 * Пропорции по реальному аппарату (~длина 3.4 м, размах 3 м): в модели 34 x 30 пикселей.
 * Нос смотрит в -Z (как голова у всех мобов).
 */
public class DroneModel extends EntityModel<DroneRenderState> {
    private final ModelPart body;
    private final ModelPart propeller;

    public DroneModel(ModelPart root) {
        super(root);
        this.body = root.getChild("body");
        this.propeller = body.getChild("propeller");
    }

    public static LayerDefinition createBodyLayer() {
        MeshDefinition mesh = new MeshDefinition();
        PartDefinition root = mesh.getRoot();

        PartDefinition body = root.addOrReplaceChild("body", CubeListBuilder.create()
                        // фюзеляж
                        .texOffs(0, 0).addBox(-2f, -2f, -15f, 4, 4, 30)
                        // нос (боевая часть)
                        .texOffs(70, 0).addBox(-1.5f, -1.5f, -18f, 3, 3, 3)
                        // дельтакрыло ступеньками: чем ближе к хвосту, тем шире
                        .texOffs(0, 55).addBox(-5f, 0f, -4f, 10, 1, 4)
                        .texOffs(0, 49).addBox(-8f, 0f, 0f, 16, 1, 4)
                        .texOffs(0, 43).addBox(-11f, 0f, 4f, 22, 1, 4)
                        .texOffs(0, 36).addBox(-15f, 0f, 8f, 30, 1, 5)
                        // кили на концах крыла
                        .texOffs(70, 10).addBox(-15f, -4f, 8f, 1, 6, 5)
                        .texOffs(84, 10).addBox(14f, -4f, 8f, 1, 6, 5)
                        // втулка винта
                        .texOffs(84, 0).addBox(-1f, -1f, 15f, 2, 2, 2),
                PartPose.offset(0f, 21f, 0f));

        body.addOrReplaceChild("propeller", CubeListBuilder.create()
                        .texOffs(94, 0).addBox(-0.5f, -4f, -0.5f, 1, 8, 1)
                        .texOffs(100, 0).addBox(-4f, -0.5f, -0.5f, 8, 1, 1),
                PartPose.offset(0f, 0f, 17.5f));

        return LayerDefinition.create(mesh, 128, 64);
    }

    @Override
    public void setupAnim(DroneRenderState state) {
        super.setupAnim(state);
        this.body.xRot = state.xRot * Mth.DEG_TO_RAD;       // тангаж: нос вниз при пикировании
        this.propeller.zRot = state.ageInTicks * 1.6f;       // вращение винта
    }
}
