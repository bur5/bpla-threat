package com.bpla.threat.entity;

import com.bpla.threat.tcc.TccRaids;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.Mth;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityDimensions;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.ai.attributes.AttributeSupplier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.List;

/**
 * Бус ТЦК: едет по заранее рассчитанному маршруту (точки по поверхности), паркуется, потом уезжает.
 * Неуязвим, сквозь блоки проходит (маршрут выбирается по дорогам и ровной земле).
 * Внутри могут сидеть задержанные игроки (их не видно, выйти нельзя).
 */
public class BusEntity extends Mob {
    public static final int IDLE = 0, DRIVING = 1, PARKED = 2;

    public long raidId;
    /** Гастрольный фургон концерта (0 — нет). */
    public long concertId;
    public static final int VARIANT_TCC = 0, VARIANT_TOUR = 1;
    private static final net.minecraft.network.syncher.EntityDataAccessor<Integer> DATA_VARIANT =
            net.minecraft.network.syncher.SynchedEntityData.defineId(BusEntity.class, net.minecraft.network.syncher.EntityDataSerializers.INT);
    private List<Vec3> route = new ArrayList<>();
    private int idx;
    private double speed = 0.3, progress;
    private int mode = IDLE;
    private int orphanTicks;

    public BusEntity(EntityType<? extends Mob> type, Level level) {
        super(type, level);
        this.setNoGravity(true);
        this.noPhysics = true;
        this.setPersistenceRequired();
    }

    public static AttributeSupplier.Builder createAttributes() {
        return Mob.createMobAttributes().add(Attributes.MAX_HEALTH, 200.0).add(Attributes.KNOCKBACK_RESISTANCE, 1.0);
    }

    @Override
    protected void registerGoals() {
    }

    @Override
    protected void defineSynchedData(net.minecraft.network.syncher.SynchedEntityData.Builder builder) {
        super.defineSynchedData(builder);
        builder.define(DATA_VARIANT, VARIANT_TCC);
    }

    public int variant() {
        return this.entityData.get(DATA_VARIANT);
    }

    public void setVariant(int v) {
        this.entityData.set(DATA_VARIANT, v);
    }

    @Override
    protected void addAdditionalSaveData(net.minecraft.world.level.storage.ValueOutput out) {
        super.addAdditionalSaveData(out);
        out.putLong("BplaRaid", raidId);
        out.putLong("BplaConcert", concertId);
        out.putInt("BplaVariant", variant());
    }

    @Override
    protected void readAdditionalSaveData(net.minecraft.world.level.storage.ValueInput in) {
        super.readAdditionalSaveData(in);
        raidId = in.getLongOr("BplaRaid", 0L);                 // после перезапуска облава не продолжается — бус уедет (сиротой)
        concertId = in.getLongOr("BplaConcert", 0L);
        setVariant(in.getIntOr("BplaVariant", VARIANT_TCC));
    }

    /** Поехать по маршруту (первая точка — где бус уже стоит). */
    public void drive(List<Vec3> points, double speed) {
        this.route = new ArrayList<>(points);
        this.idx = 0;
        this.progress = 0;
        this.speed = speed;
        this.mode = route.size() > 1 ? DRIVING : PARKED;
        if (!route.isEmpty()) face(route.get(0), route.size() > 1 ? route.get(1) : route.get(0));
    }

    public int mode() {
        return mode;
    }

    public boolean arrived() {
        return mode == PARKED;
    }

    private void face(Vec3 a, Vec3 b) {
        double dx = b.x - a.x, dz = b.z - a.z;
        if (dx * dx + dz * dz < 1e-4) return;
        float yaw = (float) (Mth.atan2(dz, dx) * Mth.RAD_TO_DEG) - 90f;
        // плавный поворот руля
        float cur = this.getYRot();
        float diff = Mth.wrapDegrees(yaw - cur);
        float nyaw = cur + Mth.clamp(diff, -6f, 6f);
        this.setYRot(nyaw);
        this.setYBodyRot(nyaw);
        this.setYHeadRot(nyaw);
        this.yBodyRotO = this.yBodyRot;
    }

    /** Вектор «вперёд» по текущему курсу. */
    public Vec3 forward() {
        float yaw = this.getYRot() * Mth.DEG_TO_RAD;
        return new Vec3(-Mth.sin(yaw), 0, Mth.cos(yaw));
    }

    /** Сдвижная дверь — правый борт, середина салона. */
    public Vec3 door() {
        Vec3 f = forward();
        Vec3 right = new Vec3(-f.z, 0, f.x);
        return this.position().add(right.scale(1.9)).add(f.scale(-0.6));
    }

    @Override
    public void tick() {
        super.tick();
        this.setDeltaMovement(Vec3.ZERO);
        this.yBodyRot = this.getYRot();             // корпус всегда по курсу (и на клиенте)
        this.yHeadRot = this.getYRot();
        if (!(this.level() instanceof ServerLevel level)) return;
        if (raidId == 0 && com.bpla.threat.tcc.CampWorld.isCamp(level) && this.tickCount > 100 && this.tickCount % 40 == 0
                && !com.bpla.threat.tcc.CampBuses.tracked(this)) {
            this.ejectPassengers();
            this.discard();                              // бус от прошлого запуска/постройки
            return;
        }
        if (concertId != 0 && !com.bpla.threat.concert.Concert.isActive(concertId)) {
            if (++orphanTicks > 40) {
                this.ejectPassengers();
                this.discard();
            }
            return;
        }
        if (raidId != 0 && !TccRaids.isActive(raidId)) {
            if (++orphanTicks > 40) {
                this.ejectPassengers();
                this.discard();
            }
            return;
        }
        if (mode != DRIVING || route.size() < 2) return;
        // замедление в конце пути и плавный разгон в начале
        double left = 0;
        for (int i = idx; i < Math.min(route.size() - 1, idx + 12); i++) left += route.get(i).distanceTo(route.get(i + 1));
        double v = speed * Mth.clamp(Math.min(left / 8.0 + 0.25, (idx + progress) / 6.0 + 0.3), 0.15, 1.0);
        double move = v;
        while (move > 0 && idx < route.size() - 1) {
            Vec3 a = route.get(idx), b = route.get(idx + 1);
            double seg = a.distanceTo(b);
            double rem = seg * (1 - progress);
            if (move < rem) {
                progress += move / seg;
                move = 0;
            } else {
                move -= rem;
                idx++;
                progress = 0;
            }
        }
        if (idx >= route.size() - 1) {
            Vec3 end = route.get(route.size() - 1);
            this.setPos(end.x, end.y, end.z);
            mode = PARKED;
            if (concertId != 0) com.bpla.threat.concert.Concert.onVanArrived(level, this);
            else TccRaids.onBusArrived(level, this);
            return;
        }
        Vec3 a = route.get(idx), b = route.get(idx + 1);
        Vec3 p = a.lerp(b, progress);
        Vec3 look = route.get(Math.min(route.size() - 1, idx + 3));
        face(p, look);
        this.setPos(p.x, p.y, p.z);
        if (this.tickCount % 4 == 0) {
            Vec3 back = p.subtract(forward().scale(3.2));
            level.sendParticles(net.minecraft.core.particles.ParticleTypes.SMOKE, back.x, back.y + 0.4, back.z, 1, 0.05, 0.05, 0.05, 0.01);
        }
    }

    @Override
    public boolean hurtServer(ServerLevel level, DamageSource source, float amount) {
        return false;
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
        return d < 256 * 256;
    }

    /** Места в салоне (локально: +z — вперёд, +x — левый борт): два ряда скамеек, переднее пассажирское, грузовой отсек. */
    private static final Vec3[] SEATS = {
            new Vec3(0.45, 0.38, 0.125), new Vec3(-0.45, 0.38, 0.125), new Vec3(0, 0.38, 0.125),
            new Vec3(0.45, 0.3, -0.875), new Vec3(-0.45, 0.3, -0.875), new Vec3(0, 0.3, -0.875),
            new Vec3(-0.45, 0.3, 1.3),
            new Vec3(0.45, 0.2, -1.7), new Vec3(-0.45, 0.2, -1.7), new Vec3(0, 0.2, -2.0),
            new Vec3(0.45, 0.2, -2.2), new Vec3(-0.45, 0.2, -2.2)};

    @Override
    protected boolean canAddPassenger(Entity passenger) {
        return this.getPassengers().size() < 12;
    }

    @Override
    protected Vec3 getPassengerAttachmentPoint(Entity passenger, EntityDimensions dimensions, float scale) {
        int i = Math.max(0, this.getPassengers().indexOf(passenger));
        return SEATS[Math.min(i, SEATS.length - 1)];
    }

    @Override
    public boolean isPickable() {
        return true;
    }
}
