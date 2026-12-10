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
    private static final Identifier TOUR = BplaThreat.id("textures/entity/bus_tour.png");

    public BusRenderer(EntityRendererProvider.Context ctx) {
        super(ctx, new BusModel(ctx.bakeLayer(BplaThreatClient.BUS_LAYER)), 1.8f);
    }

    /** Вариант фургона: 0 — бус ТЦК, 1 — гастрольный фургон концерта. */
    public static class State extends LivingEntityRenderState {
        public int variant;
    }

    @Override
    public LivingEntityRenderState createRenderState() {
        return new State();
    }

    @Override
    public void extractRenderState(BusEntity entity, LivingEntityRenderState state, float partialTick) {
        super.extractRenderState(entity, state, partialTick);
        if (state instanceof State s) s.variant = entity.variant();
    }

    @Override
    protected boolean affectedByCulling(BusEntity entity) {
        return false;
    }

    @Override
    public Identifier getTextureLocation(LivingEntityRenderState state) {
        return state instanceof State s && s.variant == BusEntity.VARIANT_TOUR ? TOUR : TEXTURE;
    }
}
