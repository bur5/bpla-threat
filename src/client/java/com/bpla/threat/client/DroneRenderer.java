package com.bpla.threat.client;

import com.bpla.threat.BplaThreat;
import com.bpla.threat.entity.DroneEntity;
import com.mojang.blaze3d.vertex.PoseStack;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.entity.MobRenderer;
import net.minecraft.resources.Identifier;
import net.minecraft.util.Mth;

public class DroneRenderer extends MobRenderer<DroneEntity, DroneRenderState, DroneModel> {
    private static final Identifier TEXTURE = BplaThreat.id("textures/entity/drone.png");

    public DroneRenderer(EntityRendererProvider.Context ctx) {
        super(ctx, new DroneModel(ctx.bakeLayer(BplaThreatClient.DRONE_LAYER)), 0.7f);
    }

    @Override
    public DroneRenderState createRenderState() {
        return new DroneRenderState();
    }

    @Override
    public void extractRenderState(DroneEntity entity, DroneRenderState state, float partialTick) {
        super.extractRenderState(entity, state, partialTick);
        state.swelling = entity.getSwelling(partialTick);
    }

    @Override
    public Identifier getTextureLocation(DroneRenderState state) {
        return TEXTURE;
    }

    // Раздувание и белое мигание перед взрывом — как у ванильного крипера
    @Override
    protected void scale(DroneRenderState state, PoseStack pose) {
        float f = state.swelling;
        float g = 1.0f + Mth.sin(f * 100.0f) * f * 0.01f;
        f = Mth.clamp(f, 0.0f, 1.0f);
        f *= f;
        f *= f;
        float h = (1.0f + f * 0.4f) * g;
        float i = (1.0f + f * 0.1f) / g;
        pose.scale(h, i, h);
    }

    @Override
    protected float getWhiteOverlayProgress(DroneRenderState state) {
        float f = state.swelling;
        return (int) (f * 10.0f) % 2 == 0 ? 0.0f : Mth.clamp(f, 0.5f, 1.0f);
    }
}
