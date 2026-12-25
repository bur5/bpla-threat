package com.bpla.threat.entity;

import com.bpla.threat.concert.Concert;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.network.chat.Component;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.EntityDataSerializers;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.tags.DamageTypeTags;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.PathfinderMob;
import net.minecraft.world.entity.ai.attributes.AttributeSupplier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.ai.goal.FloatGoal;
import net.minecraft.world.entity.ai.goal.Goal;
import net.minecraft.world.entity.ai.goal.LookAtPlayerGoal;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.phys.Vec3;

import java.util.EnumSet;

/**
 * Артист гастрольного концерта: дива (с микрофоном) или танцор подтанцовки. Сам ничего не решает —
 * им управляет {@link Concert}: куда встать, когда танцевать и какое движение. Неуязвим (кроме /kill).
 */
public class PerformerEntity extends PathfinderMob {
    public static final int DIVA = 0, DANCER = 1;
    private static final EntityDataAccessor<Integer> DATA_ROLE = SynchedEntityData.defineId(PerformerEntity.class, EntityDataSerializers.INT);
    private static final EntityDataAccessor<Integer> DATA_LOOK = SynchedEntityData.defineId(PerformerEntity.class, EntityDataSerializers.INT);
    private static final EntityDataAccessor<Integer> DATA_IDX = SynchedEntityData.defineId(PerformerEntity.class, EntityDataSerializers.INT);
    private static final EntityDataAccessor<Boolean> DATA_DANCE = SynchedEntityData.defineId(PerformerEntity.class, EntityDataSerializers.BOOLEAN);
    private static final EntityDataAccessor<Integer> DATA_MOVE = SynchedEntityData.defineId(PerformerEntity.class, EntityDataSerializers.INT);
    /** Такт номера: с какого тика мира считать доли и темп (для синхронных танцев на клиенте). */
    private static final EntityDataAccessor<Integer> DATA_BEAT0 = SynchedEntityData.defineId(PerformerEntity.class, EntityDataSerializers.INT);
    private static final EntityDataAccessor<Integer> DATA_BPM = SynchedEntityData.defineId(PerformerEntity.class, EntityDataSerializers.INT);

    public long concertId;
    /** Куда встать (сцена, место в линии подтанцовки, дверь фургона) и куда смотреть, когда стоит. */
    public Vec3 spot;
    public float faceYaw;
    /** Скорость шага к своему месту (в укрытие — бегом) и сколько дороги до укрытия уже пройдено. */
    public double pace = 0.9;
    public int roadStep;
    /** Дива: невидимый свет, который зажгли над сценой (x, y, z подряд). Если сервер упал посреди концерта — погасит его, уходя. */
    public int[] stageLights = {};
    private int orphan;
    private long sayUntil;

    public PerformerEntity(EntityType<? extends PathfinderMob> type, Level level) {
        super(type, level);
        this.setPersistenceRequired();
        if (this.getNavigation() instanceof net.minecraft.world.entity.ai.navigation.GroundPathNavigation g) g.setCanOpenDoors(true);
    }

    public static AttributeSupplier.Builder createAttributes() {
        return PathfinderMob.createMobAttributes()
                .add(Attributes.MAX_HEALTH, 40.0)
                .add(Attributes.MOVEMENT_SPEED, 0.3)
                .add(Attributes.FOLLOW_RANGE, 48.0);
    }

    @Override
    protected void defineSynchedData(SynchedEntityData.Builder builder) {
        super.defineSynchedData(builder);
        builder.define(DATA_ROLE, DANCER);
        builder.define(DATA_LOOK, 0);
        builder.define(DATA_IDX, 0);
        builder.define(DATA_DANCE, false);
        builder.define(DATA_MOVE, 0);
        builder.define(DATA_BEAT0, 0);
        builder.define(DATA_BPM, 120);
    }

    public void setBeat(long startTick, int bpm) {
        this.entityData.set(DATA_BEAT0, (int) Math.floorMod(startTick, 1_000_000L));
        this.entityData.set(DATA_BPM, bpm);
    }

    /** Сколько долей прошло с начала номера (дробное), по времени мира. */
    public double beatAt(long gameTime, float partial) {
        long start = this.entityData.get(DATA_BEAT0);
        double t = Math.floorMod(gameTime, 1_000_000L) - start + partial;
        if (t < 0) t += 1_000_000;
        return t / (1200.0 / Math.max(40, this.entityData.get(DATA_BPM)));
    }

    public int role() {
        return this.entityData.get(DATA_ROLE);
    }

    public int look() {
        return this.entityData.get(DATA_LOOK);
    }

    public int index() {
        return this.entityData.get(DATA_IDX);
    }

    public boolean dancing() {
        return this.entityData.get(DATA_DANCE);
    }

    public int move() {
        return this.entityData.get(DATA_MOVE);
    }

    public void setup(int role, int look, int idx) {
        this.entityData.set(DATA_ROLE, role);
        this.entityData.set(DATA_LOOK, look);
        this.entityData.set(DATA_IDX, idx);
        if (role == DIVA) this.setItemSlot(EquipmentSlot.MAINHAND, new ItemStack(net.minecraft.core.registries.BuiltInRegistries.ITEM.getValue(net.minecraft.resources.Identifier.withDefaultNamespace("lightning_rod"))));     // микрофон
        for (EquipmentSlot s : EquipmentSlot.values()) this.setDropChance(s, 0f);
        this.setCustomName(defaultName());
        this.setCustomNameVisible(role == DIVA);
    }

    public Component defaultName() {
        return role() == DIVA ? Concert.divaName()
                : Component.translatable(index() % 2 == 0 ? "entity.bpla_threat.performer.dancer_f" : "entity.bpla_threat.performer.dancer_m");
    }

    public void setDancing(boolean d) {
        this.entityData.set(DATA_DANCE, d);
    }

    public void setMove(int m) {
        this.entityData.set(DATA_MOVE, m);
    }

    /** Реплика над головой на 3 секунды (у дивы потом снова её имя). */
    public void say(Component line) {
        this.setCustomName(line.copy().withStyle(ChatFormatting.LIGHT_PURPLE));
        this.setCustomNameVisible(true);
        this.sayUntil = this.level().getGameTime() + 60;
    }

    @Override
    protected void registerGoals() {
        this.goalSelector.addGoal(0, new FloatGoal(this));
        this.goalSelector.addGoal(1, new SpotGoal(this));
        this.goalSelector.addGoal(1, new net.minecraft.world.entity.ai.goal.OpenDoorGoal(this, true));
        this.goalSelector.addGoal(3, new LookAtPlayerGoal(this, Player.class, 10f) {
            @Override
            public boolean canUse() {
                return !dancing() && super.canUse();
            }
        });
    }

    @Override
    public void tick() {
        super.tick();
        if (!(this.level() instanceof ServerLevel level)) return;
        if (concertId != 0 && !Concert.isActive(concertId)) {          // концерт кончился (или мир перезапущен) — уходят
            if (++orphan > 40) {
                for (int i = 0; i + 2 < stageLights.length; i += 3) {
                    BlockPos b = new BlockPos(stageLights[i], stageLights[i + 1], stageLights[i + 2]);
                    if (level.isLoaded(b) && level.getBlockState(b).is(Blocks.LIGHT)) level.setBlock(b, Blocks.AIR.defaultBlockState(), 3);
                }
                level.sendParticles(ParticleTypes.POOF, getX(), getY() + 1, getZ(), 12, 0.3, 0.5, 0.3, 0.02);
                this.discard();
            }
            return;
        }
        if (sayUntil > 0 && level.getGameTime() >= sayUntil) {
            sayUntil = 0;
            this.setCustomName(defaultName());
            this.setCustomNameVisible(role() == DIVA);
        }
        if (dancing()) {                                              // во время номера — лицом к зрителям
            this.setYRot(faceYaw);
            this.yBodyRot = faceYaw;
            this.yHeadRot = faceYaw;
        }
    }

    @Override
    public boolean hurtServer(ServerLevel level, DamageSource source, float amount) {
        if (source.is(DamageTypeTags.BYPASSES_INVULNERABILITY)) return super.hurtServer(level, source, amount);
        return false;
    }

    @Override
    public boolean isPushable() {
        return !dancing() && pace < 1;           // бегом в укрытие проходят сквозь своих, а не застревают на лестнице и у сцены
    }

    @Override
    public boolean removeWhenFarAway(double distance) {
        return false;
    }

    @Override
    protected void addAdditionalSaveData(net.minecraft.world.level.storage.ValueOutput out) {
        super.addAdditionalSaveData(out);
        out.putInt("BplaRole", role());
        out.putInt("BplaLook", look());
        out.putInt("BplaIdx", index());
        out.putLong("BplaConcert", concertId);
        if (stageLights.length > 0) out.putIntArray("BplaLights", stageLights);
    }

    @Override
    protected void readAdditionalSaveData(net.minecraft.world.level.storage.ValueInput in) {
        super.readAdditionalSaveData(in);
        this.entityData.set(DATA_ROLE, in.getIntOr("BplaRole", DANCER));
        this.entityData.set(DATA_LOOK, in.getIntOr("BplaLook", 0));
        this.entityData.set(DATA_IDX, in.getIntOr("BplaIdx", 0));
        concertId = in.getLongOr("BplaConcert", 0L);
        stageLights = in.getIntArray("BplaLights").orElseGet(() -> new int[0]);
        // призван командой /summon с BplaRole — довести костюм (микрофон, имя)
        if (!this.hasCustomName() || role() == DIVA && this.getMainHandItem().isEmpty()) setup(role(), look(), index());
    }

    /** Дойти до своего места; на месте — встать лицом к зрителям. */
    static class SpotGoal extends Goal {
        private final PerformerEntity mob;
        private int repath;
        private Vec3 last;

        SpotGoal(PerformerEntity mob) {
            this.mob = mob;
            this.setFlags(EnumSet.of(Flag.MOVE, Flag.LOOK));
        }

        @Override
        public boolean canUse() {
            return mob.spot != null;
        }

        @Override
        public boolean requiresUpdateEveryTick() {
            return true;
        }

        @Override
        public void tick() {
            Vec3 s = mob.spot;
            if (s == null) return;
            double d = mob.position().distanceToSqr(s.x, mob.getY(), s.z);
            if (d > 0.5) {
                boolean done = mob.getNavigation().isDone();
                if (done && d < 2.5 && s.equals(last)) {                       // путь пройден, но до места ещё шаг — доводка
                    mob.setPos(s.x, Math.abs(mob.getY() - s.y) <= 1.2 ? s.y : mob.getY(), s.z);
                } else if (--repath <= 0 || done || !s.equals(last)) {
                    repath = 20;
                    last = s;
                    mob.getNavigation().moveTo(s.x, s.y, s.z, mob.pace);
                }
            } else {
                mob.getNavigation().stop();
                if (!mob.dancing()) {
                    mob.setYRot(mob.faceYaw);
                    mob.yBodyRot = mob.faceYaw;
                    mob.yHeadRot = mob.faceYaw;
                }
            }
        }
    }
}
