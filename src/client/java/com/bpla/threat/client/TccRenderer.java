package com.bpla.threat.client;

import com.bpla.threat.BplaThreat;
import com.bpla.threat.entity.TccEntity;
import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.entity.HumanoidMobRenderer;
import net.minecraft.resources.Identifier;

/**
 * Работники ТЦК, командир, охрана учебки и новобранцы. Скины 128×128 на раскладке 64×64 —
 * детали (шеврон «ТЦК», флаг, кокарда) вдвое мельче обычного пикселя.
 */
public class TccRenderer extends HumanoidMobRenderer<TccEntity, TccRenderState, HumanoidModel<TccRenderState>> {
    private static final Identifier[] WORKERS = new Identifier[4], GUARDS = new Identifier[2], RECRUITS = new Identifier[3];
    private static final Identifier COMMANDER = BplaThreat.id("textures/entity/tcc/commander.png");
    private static final Identifier DOCTOR = BplaThreat.id("textures/entity/tcc/doctor.png");
    private static final Identifier COOK = BplaThreat.id("textures/entity/tcc/cook.png");
    private static final Identifier DRIVER = BplaThreat.id("textures/entity/tcc/driver.png");

    static {
        for (int i = 0; i < WORKERS.length; i++) WORKERS[i] = BplaThreat.id("textures/entity/tcc/tcc_" + i + ".png");
        for (int i = 0; i < GUARDS.length; i++) GUARDS[i] = BplaThreat.id("textures/entity/tcc/guard_" + i + ".png");
        for (int i = 0; i < RECRUITS.length; i++) RECRUITS[i] = BplaThreat.id("textures/entity/tcc/recruit_" + i + ".png");
    }

    public TccRenderer(EntityRendererProvider.Context ctx) {
        super(ctx, new HumanoidModel<>(ctx.bakeLayer(BplaThreatClient.TCC_LAYER)), 0.5f);
    }

    @Override
    public TccRenderState createRenderState() {
        return new TccRenderState();
    }

    @Override
    public void extractRenderState(TccEntity entity, TccRenderState state, float partialTick) {
        super.extractRenderState(entity, state, partialTick);
        int v = Math.floorMod(entity.getUUID().hashCode() / 7, 12);
        state.skin = switch (entity.role()) {
            case TccEntity.COMMANDER, TccEntity.OFFICER -> 100;
            case TccEntity.DOCTOR -> 101;
            case TccEntity.COOK -> 102;
            case TccEntity.DRIVER -> 103;
            case TccEntity.GUARD, TccEntity.TOWER, TccEntity.DUTY -> 200 + v % GUARDS.length;
            case TccEntity.RECRUIT -> 300 + v % RECRUITS.length;
            default -> v % WORKERS.length;
        };
    }

    @Override
    public Identifier getTextureLocation(TccRenderState state) {
        int s = state.skin;
        if (s == 100) return COMMANDER;
        if (s == 101) return DOCTOR;
        if (s == 102) return COOK;
        if (s == 103) return DRIVER;
        if (s >= 300) return RECRUITS[s - 300];
        if (s >= 200) return GUARDS[s - 200];
        return WORKERS[s];
    }
}
