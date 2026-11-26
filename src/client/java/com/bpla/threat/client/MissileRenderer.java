package com.bpla.threat.client;

import com.bpla.threat.BplaThreat;
import com.bpla.threat.entity.MissileEntity;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.entity.MobRenderer;
import net.minecraft.client.renderer.entity.state.LivingEntityRenderState;
import net.minecraft.resources.Identifier;

public class MissileRenderer extends MobRenderer<MissileEntity, LivingEntityRenderState, MissileModel> {
    private static final Identifier TEXTURE = BplaThreat.id("textures/entity/missile.png");

    public MissileRenderer(EntityRendererProvider.Context ctx) {
        super(ctx, new MissileModel(ctx.bakeLayer(BplaThreatClient.MISSILE_LAYER)), 0f);
    }

    @Override
    public LivingEntityRenderState createRenderState() {
        return new LivingEntityRenderState();
    }

    @Override
    public Identifier getTextureLocation(LivingEntityRenderState state) {
        return TEXTURE;
    }
}
