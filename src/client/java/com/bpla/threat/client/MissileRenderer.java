package com.bpla.threat.client;

import com.bpla.threat.BplaThreat;
import com.bpla.threat.entity.MissileEntity;
import com.mojang.blaze3d.vertex.PoseStack;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.entity.MobRenderer;
import net.minecraft.resources.Identifier;

/** Три вида ракет: разные окраска и размер; боевой блок «Орешника» — маленький тёмный. */
public class MissileRenderer extends MobRenderer<MissileEntity, MissileRenderState, MissileModel> {
    private static final Identifier[] TEXTURES = {
            BplaThreat.id("textures/entity/missile_iskander.png"),
            BplaThreat.id("textures/entity/missile_kinzhal.png"),
            BplaThreat.id("textures/entity/missile_oreshnik.png"),
            BplaThreat.id("textures/entity/missile_oreshnik.png")};
    private static final float[] SCALE = {2.5f, 2.2f, 3.4f, 0.9f};

    public MissileRenderer(EntityRendererProvider.Context ctx) {
        super(ctx, new MissileModel(ctx.bakeLayer(BplaThreatClient.MISSILE_LAYER)), 0f);
    }

    @Override
    public MissileRenderState createRenderState() {
        return new MissileRenderState();
    }

    @Override
    public void extractRenderState(MissileEntity entity, MissileRenderState state, float partialTick) {
        super.extractRenderState(entity, state, partialTick);
        state.type = Math.max(0, Math.min(3, entity.missileType()));
    }

    @Override
    protected boolean affectedByCulling(com.bpla.threat.entity.MissileEntity entity) {
        return false;      // модель крупнее хитбокса — не пропадать у края экрана
    }

    @Override
    protected void scale(MissileRenderState state, PoseStack pose) {
        float s = SCALE[state.type];
        pose.scale(s, s, s);
    }

    @Override
    public Identifier getTextureLocation(MissileRenderState state) {
        return TEXTURES[state.type];
    }
}
