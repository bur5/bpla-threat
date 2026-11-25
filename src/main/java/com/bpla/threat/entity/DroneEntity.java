package com.bpla.threat.entity;

import com.bpla.threat.BplaConfig;
import com.bpla.threat.ModSounds;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.ai.village.poi.PoiManager;
import net.minecraft.world.entity.ai.village.poi.PoiTypes;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.util.Mth;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.monster.Creeper;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;

import java.util.concurrent.ThreadLocalRandom;

/**
 * БПЛА: наследник крипера. Фитиль и взрыв полностью ванильные (сила как у крипера,
 * ломает блоки, если включён mobGriefing). Меняется только полёт и выбор цели:
 * дрон атакует только игроков под открытым небом.
 */
public class DroneEntity extends Creeper {
    private Vec3 waypoint;
    private int waypointTimer;
    private int targetCheckTimer;

    public DroneEntity(EntityType<? extends Creeper> type, Level level) {
        super(type, level);
        this.setNoGravity(true);
    }

    /** Ванильные цели крипера (ходьба, поиск пути) дрону не нужны. */
    @Override
    protected void registerGoals() {
    }

    // ---------- Открытое небо ----------

    /** Над глазами нет ни одного блока (крыша, потолок пещеры, листва, стекло). */
    public static boolean isExposed(Level level, Entity e) {
        int top = level.getHeight(Heightmap.Types.MOTION_BLOCKING, Mth.floor(e.getX()), Mth.floor(e.getZ()));
        return Mth.floor(e.getEyeY()) >= top;
    }

    private static int surfaceY(Level level, double x, double z) {
        return level.getHeight(Heightmap.Types.MOTION_BLOCKING, Mth.floor(x), Mth.floor(z));
    }

    /** Сколько блоков от глаз до верхнего блока над головой (0 — открытое небо). */
    private static int roofDepth(Level level, Entity e) {
        int top = level.getHeight(Heightmap.Types.MOTION_BLOCKING, Mth.floor(e.getX()), Mth.floor(e.getZ()));
        return Math.max(0, top - Mth.floor(e.getEyeY()));
    }

    // ---------- Громоотвод = РЭБ ----------

    /** Есть ли рядом громоотвод (любой: медный, окисленный, вощёный). Быстрый поиск через POI, без перебора блоков. */
    public static boolean nearLightningRod(ServerLevel level, BlockPos pos) {
        int r = BplaConfig.get().lightningRodRadius;
        if (r <= 0) return false;
        return level.getPoiManager()
                .findClosest(h -> h.is(PoiTypes.LIGHTNING_ROD), pos, r, PoiManager.Occupancy.ANY)
                .isPresent();
    }

    private boolean isValidTarget(Entity e) {
        if (!(e instanceof Player p) || !p.isAlive() || p.isCreative() || p.isSpectator()) return false;
        if (!(this.level() instanceof ServerLevel level)) return false;
        BplaConfig cfg = BplaConfig.get();
        int depth = roofDepth(level, p);
        boolean reachable = depth == 0 || (cfg.attackSheltered && depth <= cfg.shelterMaxDepth);
        return reachable && !nearLightningRod(level, p.blockPosition());
    }

    /** Куда бить: игрок под открытым небом — в него; игрок в доме — в крышу над ним. */
    private Vec3 aimPoint(Level level, LivingEntity target) {
        if (roofDepth(level, target) == 0) {
            return new Vec3(target.getX(), target.getEyeY() - 0.3, target.getZ());
        }
        return new Vec3(target.getX(), surfaceY(level, target.getX(), target.getZ()) + 0.2, target.getZ());
    }

    // ---------- Подавление ----------

    private boolean jammed;
    private int jamCheckTimer;

    /** Дрон потерял управление: мотор глохнет, он падает и разбивается. */
    private void jammedTick(ServerLevel level) {
        this.setTarget(null);
        this.setNoGravity(false);
        this.setYRot(this.getYRot() + 25f);          // штопор
        this.yBodyRot = this.getYRot();
        this.setXRot(60f);
        if (this.onGround() || this.isInWater() || this.horizontalCollision) {
            if (BplaConfig.get().jammedDronesExplode) {
                this.ignite();
            } else {
                this.kill(level);                     // разбился без взрыва, дроп остаётся
            }
        }
    }

    // ---------- Логика полёта ----------

    @Override
    public void tick() {
        super.tick(); // здесь же работает ванильный фитиль и взрыв
        if (!this.isAlive() || !(this.level() instanceof ServerLevel level)) return;

        BplaConfig cfg = BplaConfig.get();

        // подавление громоотводом
        if (!jammed && !this.isIgnited() && --jamCheckTimer <= 0) {
            jamCheckTimer = 10;
            if (nearLightningRod(level, this.blockPosition())) {
                jammed = true;
                this.playSound(ModSounds.DRONE_HURT, 2.0f, 0.6f);
            }
        }
        if (jammed) {
            if (!this.isIgnited()) jammedTick(level);
            return;
        }

        this.resetFallDistance();

        // звук мотора (клип 2 сек.)
        if (this.tickCount % 40 == 0) {
            this.playSound(ModSounds.DRONE_BUZZ, 3.0f, 0.95f + this.random.nextFloat() * 0.1f);
        }

        // выбор цели
        LivingEntity target = this.getTarget();
        if (--targetCheckTimer <= 0) {
            targetCheckTimer = 10;
            if (target != null && !isValidTarget(target) && !this.isIgnited()) {
                target = null; // игрок спрятался
            }
            if (target == null) {
                Player p = level.getNearestPlayer(this.getX(), this.getY(), this.getZ(), cfg.detectRange, this::isValidTarget);
                target = p;
            }
            this.setTarget(target);
        }

        Vec3 pos = this.position();
        Vec3 desired;

        if (target != null) {
            Vec3 tPos = aimPoint(level, target);
            double dx = tPos.x - pos.x, dz = tPos.z - pos.z;
            double horiz = Math.sqrt(dx * dx + dz * dz);
            double dist = pos.distanceTo(tPos);

            if (horiz > cfg.diveDistance && !this.isIgnited()) {
                // крейсерский полёт к цели на высоте
                double cruiseY = cruiseAltitude(level, pos, dx / Math.max(horiz, 0.001), dz / Math.max(horiz, 0.001), tPos.y, cfg);
                desired = new Vec3(dx, cruiseY - pos.y, dz).normalize().scale(cfg.cruiseSpeed);
            } else {
                // пикирование
                double speed = this.isIgnited() ? cfg.diveSpeed * 0.6 : cfg.diveSpeed;
                desired = tPos.subtract(pos).normalize().scale(speed);
                if (!this.isIgnited() && (dist < cfg.igniteDistance || this.horizontalCollision || this.verticalCollision)) {
                    this.ignite(); // дальше как у обычного крипера: шипение 1.5 сек и взрыв
                }
            }
        } else {
            // патрулирование
            if (waypoint == null || --waypointTimer <= 0 || pos.distanceToSqr(waypoint) < 9) {
                ThreadLocalRandom r = ThreadLocalRandom.current();
                double wx = pos.x + r.nextDouble(-24, 24);
                double wz = pos.z + r.nextDouble(-24, 24);
                waypoint = new Vec3(wx, surfaceY(level, wx, wz) + cfg.cruiseHeight, wz);
                waypointTimer = 200;
            }
            double dx = waypoint.x - pos.x, dz = waypoint.z - pos.z;
            double horiz = Math.max(Math.sqrt(dx * dx + dz * dz), 0.001);
            double cruiseY = cruiseAltitude(level, pos, dx / horiz, dz / horiz, waypoint.y - cfg.cruiseHeight, cfg);
            desired = new Vec3(dx, cruiseY - pos.y, dz).normalize().scale(cfg.cruiseSpeed * 0.6);
        }

        // упёрся в стену во время крейсерского полёта — набираем высоту
        if (this.horizontalCollision && !this.isIgnited()) {
            desired = desired.add(0, 0.3, 0);
        }

        // плавность (инерция)
        Vec3 vel = this.getDeltaMovement().scale(0.8).add(desired.scale(0.2));
        this.setDeltaMovement(vel);

        // поворот корпуса по направлению полёта
        double hv = Math.sqrt(vel.x * vel.x + vel.z * vel.z);
        if (hv > 0.01) {
            float yaw = (float) (Mth.atan2(vel.z, vel.x) * Mth.RAD_TO_DEG) - 90.0f;
            float newYaw = Mth.rotLerp(0.3f, this.getYRot(), yaw);
            this.setYRot(newYaw);
            this.yBodyRot = newYaw;
            this.setYHeadRot(newYaw);
        }
        float pitch = (float) (-Mth.atan2(vel.y, Math.max(hv, 0.001)) * Mth.RAD_TO_DEG);
        this.setXRot(Mth.clamp(pitch, -60f, 75f));
    }

    /** Высота полёта: над рельефом под собой и чуть впереди. */
    private static double cruiseAltitude(Level level, Vec3 pos, double dirX, double dirZ, double targetY, BplaConfig cfg) {
        int here = surfaceY(level, pos.x, pos.z);
        int ahead = surfaceY(level, pos.x + dirX * 5, pos.z + dirZ * 5);
        double base = Math.max(Math.max(here, ahead), targetY);
        return Math.min(base + cfg.cruiseHeight, level.getMaxY() - 2);
    }

    // ---------- Звуки ----------

    @Override
    protected SoundEvent getHurtSound(DamageSource source) {
        return ModSounds.DRONE_HURT;
    }

    @Override
    protected SoundEvent getDeathSound() {
        return ModSounds.DRONE_DEATH;
    }
}
