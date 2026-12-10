package com.bpla.threat.client;

import com.bpla.threat.BplaThreat;
import com.bpla.threat.entity.PerformerEntity;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.entity.HumanoidMobRenderer;
import net.minecraft.resources.Identifier;

/** Дива и подтанцовка: скины performer/diva.png (tools/diva_custom.py) и dancer_I.png (tools/gen_performers.py). */
public class PerformerRenderer extends HumanoidMobRenderer<PerformerEntity, PerformerRenderState, PerformerModel> {
    private static final Identifier DIVA = BplaThreat.id("textures/entity/performer/diva.png");
    private static final Identifier[] DANCER = new Identifier[4];

    static {
        for (int i = 0; i < 4; i++) DANCER[i] = BplaThreat.id("textures/entity/performer/dancer_" + i + ".png");
    }

    public PerformerRenderer(EntityRendererProvider.Context ctx) {
        super(ctx, new PerformerModel(ctx.bakeLayer(BplaThreatClient.PERFORMER_LAYER)), 0.5f);
    }

    @Override
    public PerformerRenderState createRenderState() {
        return new PerformerRenderState();
    }

    @Override
    public void extractRenderState(PerformerEntity entity, PerformerRenderState state, float partialTick) {
        super.extractRenderState(entity, state, partialTick);
        state.role = entity.role();
        state.idx = Math.floorMod(entity.index(), 4);
        state.dancing = entity.dancing();
        state.move = entity.move();
        state.beat = (float) entity.beatAt(entity.level().getGameTime(), partialTick);
    }

    @Override
    public Identifier getTextureLocation(PerformerRenderState state) {
        return state.role == PerformerEntity.DIVA ? DIVA : DANCER[state.idx];
    }
}
