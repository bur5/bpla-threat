package com.bpla.threat.entity;

import com.bpla.threat.BallisticManager;
import com.bpla.threat.BplaConfig;
import com.bpla.threat.BplaStats;
import com.bpla.threat.Effects;
import com.bpla.threat.ModEntities;
import com.bpla.threat.ModSounds;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.EntityDataSerializers;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.Mth;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.Vec3;

import java.util.concurrent.ThreadLocalRandom;

/**
 * Баллистическая ракета. Три типа:
 * 0 «Искандер» — основной; 1 «Кинжал» — быстрее и труднее перехватить; 2 «Орешник» — очень редкий,
 * над целью разделяется на 6 боевых блоков (тип 3 — боевой блок).
 */
public class MissileEntity extends Mob {
    public static final int ISKANDER = 0, KINZHAL = 1, ORESHNIK = 2, WARHEAD = 3;
    public static final String[] NAMES = {"iskander", "kinzhal", "oreshnik", "warhead"};
    private static final EntityDataAccessor<Integer> DATA_TYPE = SynchedEntityData.defineId(MissileEntity.class, EntityDataSerializers.INT);

    private Vec3 velocity;
    private Vec3 aim;
    private Vec3 prevPos;

    public MissileEntity(EntityType<? extends Mob> type, Level level) {
        super(type, level);
        this.setNoGravity(true);
        this.setPersistenceRequired();
    }

    @Override
    protected void defineSynchedData(SynchedEntityData.Builder builder) {
        super.defineSynchedData(builder);
        builder.define(DATA_TYPE, ISKANDER);
    }

    public int missileType() {
        return this.entityData.get(DATA_TYPE);
    }

    public void setMissileType(int t) {
        this.entityData.set(DATA_TYPE, Mth.clamp(t, 0, 3));
    }

    /** Скорость типа относительно базовой missileSpeed. */
    public static double speedFactor(int t) {
        return switch (t) {
            case KINZHAL -> 1.6;
            case ORESHNIK -> 1.3;
            case WARHEAD -> 1.4;
            default -> 1.0;
        };
    }

    /** Множитель шанса перехвата. */
    public double interceptFactor() {
        return switch (missileType()) {
            case KINZHAL -> 0.4;
            case ORESHNIK -> 0.15;
            case WARHEAD -> 0.5;
            default -> 1.0;
        };
    }

    private float power() {
        double p = BplaConfig.get().ballisticPower;
        return (float) switch (missileType()) {
            case KINZHAL -> p * 1.1;
            case ORESHNIK -> p * 1.3;
            case WARHEAD -> p * 0.75;
            default -> p;
        };
    }

    public void launch(Vec3 from, Vec3 target, double speed) {
        this.setPos(from.x, from.y, from.z);
        this.aim = target;
        this.velocity = target.subtract(from).normalize().scale(speed);
        this.setDeltaMovement(velocity);
        double hv = Math.sqrt(velocity.x * velocity.x + velocity.z * velocity.z);
        this.setYRot((float) (Mth.atan2(velocity.z, velocity.x) * Mth.RAD_TO_DEG) - 90f);
        this.setYBodyRot(this.getYRot());
        this.setXRot((float) (-Mth.atan2(velocity.y, hv) * Mth.RAD_TO_DEG));
    }

    @Override
    protected void registerGoals() {
    }

    @Override
    public boolean hurtServer(ServerLevel level, DamageSource source, float amount) {
        return false; // стрелами и мечом не сбить
    }

    @Override
    public boolean isPushable() {
        return false;
    }

    @Override
    public boolean removeWhenFarAway(double distance) {
        return false;
    }

    @Override
    public boolean shouldRenderAtSqrDistance(double d) {
        return d < 512 * 512;
    }

    @Override
    public void tick() {
        super.tick();
        if (!(this.level() instanceof ServerLevel level) || this.isRemoved()) return;
        if (velocity == null) velocity = new Vec3(0, -BplaConfig.get().missileSpeed, 0); // после загрузки мира
        Vec3 now = this.position();
        // Инверсионный след: белый дым вдоль всего пройденного за тик пути (без «метеорного» огня)
        Vec3 from = prevPos == null ? now.subtract(velocity) : prevPos;
        double len = from.distanceTo(now);
        int steps = Math.max(1, (int) (len / 0.8));
        boolean small = missileType() == WARHEAD;
        for (int i = 0; i < steps; i++) {
            Vec3 p = from.lerp(now, i / (double) steps).add(0, small ? 2.0 : 6.4, 0);
            level.sendParticles(ParticleTypes.CAMPFIRE_COSY_SMOKE, true, true, p.x, p.y, p.z, 1, 0.05, 0.05, 0.05, 0.005);
            if (i % 2 == 0) level.sendParticles(ParticleTypes.CLOUD, true, true, p.x, p.y, p.z, 1, 0.15, 0.15, 0.15, 0.01);
        }
        // маленький факел у сопла
        level.sendParticles(ParticleTypes.SMALL_FLAME, true, true, now.x, now.y + (small ? 1.8 : 6.1), now.z, 4, 0.1, 0.15, 0.1, 0.0);
        level.sendParticles(ParticleTypes.FLAME, true, true, now.x, now.y + (small ? 2.0 : 6.4), now.z, 2, 0.12, 0.2, 0.12, 0.0);
        prevPos = now;

        // «Орешник»: разделение на боевые блоки на высоте ~70 блоков над целью
        if (missileType() == ORESHNIK && aim != null && this.getY() - aim.y < 70) {
            split(level);
            return;
        }
        if (this.horizontalCollision || this.verticalCollision || this.onGround() || this.isInWater() || this.getY() < level.getMinY() + 2) {
            impact(level);
            return;
        }
        this.setDeltaMovement(velocity);
    }

    private void split(ServerLevel level) {
        Vec3 p = this.position();
        ThreadLocalRandom r = ThreadLocalRandom.current();
        this.discard();
        level.sendParticles(ParticleTypes.EXPLOSION, true, true, p.x, p.y, p.z, 3, 1, 1, 1, 0);
        level.sendParticles(ParticleTypes.CLOUD, true, true, p.x, p.y, p.z, 40, 2, 2, 2, 0.1);
        int n = 6;
        double base = BplaConfig.get().missileSpeed * speedFactor(WARHEAD);
        for (int i = 0; i < n; i++) {
            double a = i * Math.PI * 2 / n + r.nextDouble(-0.3, 0.3);
            double d = r.nextDouble(6, 16);
            Vec3 t = new Vec3(aim.x + Math.cos(a) * d, aim.y, aim.z + Math.sin(a) * d);
            t = new Vec3(t.x, level.getHeight(net.minecraft.world.level.levelgen.Heightmap.Types.MOTION_BLOCKING, Mth.floor(t.x), Mth.floor(t.z)), t.z);
            MissileEntity w = new MissileEntity(ModEntities.MISSILE, level);
            w.setMissileType(WARHEAD);
            w.launch(p, t, base);
            level.addFreshEntity(w);
            BallisticManager.onSplitChild();
        }
        BallisticManager.onSplit(level, p);
    }

    /** Удар прямо здесь (проверка прочности укрытий). */
    public void blast(ServerLevel level) {
        impact(level);
    }

    private void impact(ServerLevel level) {
        Vec3 p = this.position();
        this.discard();
        // штатный звук взрыва глушим: звук прилёта — запись, которая придёт с задержкой
        float power = power();
        com.bpla.threat.Restore.guard(level, p, power * 2.0 + 2, () ->
                level.explode(this, null, com.bpla.threat.shelter.ShelterBlastShield.at(level, p.x, p.y, p.z), p.x, p.y, p.z, power, false,
                        Level.ExplosionInteraction.TNT, ParticleTypes.EXPLOSION, ParticleTypes.EXPLOSION_EMITTER,
                        net.minecraft.util.random.WeightedList.of(), BuiltInRegistries.SOUND_EVENT.wrapAsHolder(ModSounds.SILENT)));
        level.sendParticles(ParticleTypes.EXPLOSION_EMITTER, p.x, p.y + 1, p.z, 3, 2, 1, 2, 0);
        level.sendParticles(ParticleTypes.CAMPFIRE_SIGNAL_SMOKE, true, true, p.x, p.y + 1, p.z, 30, 2.5, 1, 2.5, 0.02);
        BallisticManager.onImpact(level, p, missileType());
    }

    /** Сбита зенитной ракетой в воздухе. */
    public void intercept(ServerLevel level) {
        Vec3 p = this.position();
        this.discard();
        Effects.airBurst(level, p, true, 2.5f);
        BplaStats.global().missilesIntercepted++;
        BallisticManager.onIntercept(level, p);
        com.bpla.threat.ModDiscs.maybeDrop(level, p, BplaConfig.get().discChanceMissile);
    }
}
