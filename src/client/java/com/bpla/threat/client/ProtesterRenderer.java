package com.bpla.threat.client;

import com.bpla.threat.BplaThreat;
import com.bpla.threat.entity.ProtesterEntity;
import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.entity.HumanoidMobRenderer;
import net.minecraft.resources.Identifier;

/** Протестующий: обычная фигура человека, 8 вариантов тёплой одежды. */
public class ProtesterRenderer extends HumanoidMobRenderer<ProtesterEntity, ProtesterRenderState, HumanoidModel<ProtesterRenderState>> {
    private static final Identifier[] SKINS = new Identifier[ProtesterEntity.VARIANTS];

    static {
        for (int i = 0; i < SKINS.length; i++) SKINS[i] = BplaThreat.id("textures/entity/protester/protester_" + i + ".png");
    }

    public ProtesterRenderer(EntityRendererProvider.Context ctx) {
        super(ctx, new HumanoidModel<>(ctx.bakeLayer(BplaThreatClient.PROTESTER_LAYER)), 0.5f);
    }

    @Override
    public ProtesterRenderState createRenderState() {
        return new ProtesterRenderState();
    }

    @Override
    public void extractRenderState(ProtesterEntity entity, ProtesterRenderState state, float partialTick) {
        super.extractRenderState(entity, state, partialTick);
        state.variant = ProtesterEntity.variantOf(entity.getUUID());
    }

    @Override
    public Identifier getTextureLocation(ProtesterRenderState state) {
        return SKINS[Math.floorMod(state.variant, SKINS.length)];
    }
}
