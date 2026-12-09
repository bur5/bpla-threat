package com.bpla.threat.client;

import com.bpla.threat.BplaThreat;
import com.bpla.threat.entity.BusEntity;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.entity.MobRenderer;
import net.minecraft.client.renderer.entity.state.LivingEntityRenderState;
import net.minecraft.resources.Identifier;

/** Бус ТЦК: модель крупнее хитбокса, поэтому не отсекается у края экрана. */
public class BusRenderer extends MobRenderer<BusEntity, LivingEntityRenderState, BusModel> {
    private static final Identifier TEXTURE = BplaThreat.id("textures/entity/bus.png");

    public BusRenderer(EntityRendererProvider.Context ctx) {
        super(ctx, new BusModel(ctx.bakeLayer(BplaThreatClient.BUS_LAYER)), 1.8f);
    }

    @Override
    public LivingEntityRenderState createRenderState() {
        return new LivingEntityRenderState();
    }

    @Override
    protected boolean affectedByCulling(BusEntity entity) {
        return false;
    }

    @Override
    public Identifier getTextureLocation(LivingEntityRenderState state) {
        return TEXTURE;
    }
}
