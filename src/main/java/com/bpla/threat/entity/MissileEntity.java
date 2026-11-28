package com.bpla.threat.entity;

import com.bpla.threat.BallisticManager;
import com.bpla.threat.BplaConfig;
import com.bpla.threat.BplaStats;
import com.bpla.threat.Effects;
import com.bpla.threat.ModSounds;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.Vec3;

/** Баллистическая ракета: падает почти вертикально, взрыв мощнее крипера в 2–3 раза, оставляет воронку. */
public class MissileEntity extends Mob {
    private Vec3 velocity;

    public MissileEntity(EntityType<? extends Mob> type, Level level) {
        super(type, level);
        this.setNoGravity(true);
        this.setPersistenceRequired();
    }

    public void launch(Vec3 from, Vec3 target, double speed) {
        this.setPos(from.x, from.y, from.z);
        this.velocity = target.subtract(from).normalize().scale(speed);
        this.setDeltaMovement(velocity);
        double hv = Math.sqrt(velocity.x * velocity.x + velocity.z * velocity.z);
        this.setYRot((float) (Mth.atan2(velocity.z, velocity.x) * Mth.RAD_TO_DEG) - 90f);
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
    public void tick() {
        super.tick();
        if (!(this.level() instanceof ServerLevel level) || this.isRemoved()) return;
        if (velocity == null) velocity = new Vec3(0, -BplaConfig.get().missileSpeed, 0); // после загрузки мира
        // огненный след
        level.sendParticles(ParticleTypes.FLAME, this.getX(), this.getY() + 2.2, this.getZ(), 6, 0.15, 0.4, 0.15, 0.02);
        level.sendParticles(ParticleTypes.LARGE_SMOKE, this.getX(), this.getY() + 2.6, this.getZ(), 3, 0.2, 0.6, 0.2, 0.01);

        if (this.horizontalCollision || this.verticalCollision || this.onGround() || this.isInWater() || this.getY() < level.getMinY() + 2) {
            impact(level);
            return;
        }
        this.setDeltaMovement(velocity);
    }

    private void impact(ServerLevel level) {
        Vec3 p = this.position();
        this.discard();
        // звук взрыва уже есть в записи прилёта — штатный звук взрыва глушим
        float power = (float) BplaConfig.get().ballisticPower;
        com.bpla.threat.Restore.guard(level, p, power * 2.0 + 2, () ->
                level.explode(this, null, null, p.x, p.y, p.z, power, false,
                        Level.ExplosionInteraction.TNT, ParticleTypes.EXPLOSION, ParticleTypes.EXPLOSION_EMITTER,
                        net.minecraft.util.random.WeightedList.of(), BuiltInRegistries.SOUND_EVENT.wrapAsHolder(ModSounds.SILENT)));
        level.sendParticles(ParticleTypes.EXPLOSION_EMITTER, p.x, p.y + 1, p.z, 3, 2, 1, 2, 0);
        BallisticManager.onImpact(level, p);
    }

    /** Сбита зенитной ракетой в воздухе. */
    public void intercept(ServerLevel level) {
        Vec3 p = this.position();
        this.discard();
        Effects.airBurst(level, p, true, 2.5f);
        BplaStats.global().missilesIntercepted++;
        BallisticManager.onIntercept(level, p);
    }
}
