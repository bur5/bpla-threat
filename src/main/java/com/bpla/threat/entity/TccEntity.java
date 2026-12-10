package com.bpla.threat.entity;

import com.bpla.threat.BplaConfig;
import com.bpla.threat.tcc.TccRaids;
import net.minecraft.network.chat.Component;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.EntityDataSerializers;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.util.Mth;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.PathfinderMob;
import net.minecraft.world.entity.ai.attributes.AttributeSupplier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.ai.goal.FloatGoal;
import net.minecraft.world.entity.ai.goal.Goal;
import net.minecraft.world.entity.ai.goal.LookAtPlayerGoal;
import net.minecraft.world.entity.ai.goal.MeleeAttackGoal;
import net.minecraft.world.entity.ai.goal.OpenDoorGoal;
import net.minecraft.world.entity.ai.goal.RandomLookAroundGoal;
import net.minecraft.world.entity.ai.goal.WaterAvoidingRandomStrollGoal;
import net.minecraft.world.entity.ai.goal.target.HurtByTargetGoal;
import net.minecraft.world.entity.ai.goal.target.NearestAttackableTargetGoal;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.Vec3;

import java.util.EnumSet;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Работник ТЦК. Роли: с щитом и дубинкой, с мечом, командир (с повесткой), патруль (ищет беглецов),
 * охрана учебки, новобранец учебки. Во время облавы ловит взрослых жителей (бьёт, но не убивает),
 * берёт на поводок и ведёт к бусу; пытается задержать игрока. Железные големы считают их врагами.
 */
public class TccEntity extends PathfinderMob implements Enemy {
    public static final int SHIELD = 0, SWORD = 1, COMMANDER = 2, PATROL = 3, GUARD = 4, RECRUIT = 5,
            OFFICER = 6, COOK = 7, DOCTOR = 8, DUTY = 9, DRIVER = 10, TOWER = 11;
    private static final EntityDataAccessor<Integer> DATA_ROLE = SynchedEntityData.defineId(TccEntity.class, EntityDataSerializers.INT);

    /** Облава, к которой относится (0 — нет). */
    public long raidId;
    /** Кого ведёт к бусу: житель на поводке или задержанный игрок. */
    public UUID captive;
    /** Охотится за игроками (командир и часть группы), остальные — за жителями. */
    public boolean huntsPlayers;
    private boolean equipped;
    private int orphanTicks;
    /** Учебка: своё место (пост, кабинет, кухня), маршрут патруля (−1 — нет). */
    public net.minecraft.core.BlockPos home;
    public int patrolRoute = -1, patrolIdx;
    /** Патруль «У розшуку»: за кем охотится. */
    public UUID hunting;
    public long bornAt;
    /** Облава: когда снова можно ловить жителя (после доставки — передышка). */
    public long nextCapture;
    /** Учебка: номер постройки, к которой относится. */
    public int campGen = -1;
    private int aiLod;
    /** Реплика над головой: до какого тика показывать; пауза между репликами. */
    public long sayUntil, sayCooldown;
    private boolean nameChecked;

    public TccEntity(EntityType<? extends PathfinderMob> type, Level level) {
        super(type, level);
        this.setPersistenceRequired();
        if (this.getNavigation() instanceof net.minecraft.world.entity.ai.navigation.GroundPathNavigation g) g.setCanOpenDoors(true);
    }

    public static AttributeSupplier.Builder createAttributes() {
        return PathfinderMob.createMobAttributes()
                .add(Attributes.MAX_HEALTH, 24.0)
                .add(Attributes.MOVEMENT_SPEED, 0.33)
                .add(Attributes.ATTACK_DAMAGE, 3.0)
                .add(Attributes.ARMOR, 4.0)
                .add(Attributes.KNOCKBACK_RESISTANCE, 0.2)
                .add(Attributes.FOLLOW_RANGE, 32.0);
    }

    @Override
    protected void defineSynchedData(SynchedEntityData.Builder builder) {
        super.defineSynchedData(builder);
        builder.define(DATA_ROLE, SHIELD);
    }

    public int role() {
        return this.entityData.get(DATA_ROLE);
    }

    public void setRole(int r) {
        this.entityData.set(DATA_ROLE, Mth.clamp(r, 0, TOWER));
        equipped = false;
    }

    public boolean isCommander() {
        return role() == COMMANDER;
    }

    @Override
    protected void addAdditionalSaveData(net.minecraft.world.level.storage.ValueOutput out) {
        super.addAdditionalSaveData(out);
        out.putInt("BplaRole", role());
        out.putLong("BplaRaid", raidId);
        out.putBoolean("BplaEquipped", equipped);
        out.putLong("BplaHome", home == null ? Long.MIN_VALUE : home.asLong());
        out.putInt("BplaPatrol", patrolRoute);
        out.putInt("BplaGen", campGen);
        if (hunting != null) out.putString("BplaHunt", hunting.toString());
    }

    @Override
    protected void readAdditionalSaveData(net.minecraft.world.level.storage.ValueInput in) {
        super.readAdditionalSaveData(in);
        this.entityData.set(DATA_ROLE, in.getIntOr("BplaRole", SHIELD));
        raidId = in.getLongOr("BplaRaid", 0L);
        equipped = in.getBooleanOr("BplaEquipped", false);
        long h = in.getLongOr("BplaHome", Long.MIN_VALUE);
        home = h == Long.MIN_VALUE ? null : net.minecraft.core.BlockPos.of(h);
        patrolRoute = in.getIntOr("BplaPatrol", -1);
        campGen = in.getIntOr("BplaGen", -1);
        String hu = in.getStringOr("BplaHunt", "");
        hunting = hu.isEmpty() ? null : UUID.fromString(hu);
    }

    public void setHome(net.minecraft.core.BlockPos p) {
        this.home = p;
    }

    /** Люди учебки (не облава): у них свой распорядок. */
    public boolean campRole() {
        int r = role();
        return r == GUARD || r == RECRUIT || r >= OFFICER;
    }

    // ================= ИИ =================

    @Override
    protected void registerGoals() {
        this.goalSelector.addGoal(0, new FloatGoal(this));
        this.goalSelector.addGoal(1, new OpenDoorGoal(this, true));
        this.goalSelector.addGoal(2, new EscortGoal(this));
        this.goalSelector.addGoal(3, new MeleeAttackGoal(this, 1.15, false) {
            @Override
            public boolean canUse() {
                return captive == null && role() != RECRUIT && super.canUse();
            }

            @Override
            public boolean canContinueToUse() {
                return captive == null && super.canContinueToUse();
            }
        });
        this.goalSelector.addGoal(3, new DocCheckGoal(this));
        this.goalSelector.addGoal(4, new CaptureGoal(this));
        this.goalSelector.addGoal(5, new ReturnToBusGoal(this));
        this.goalSelector.addGoal(5, new CampGoal(this));
        this.goalSelector.addGoal(6, new WaterAvoidingRandomStrollGoal(this, 0.7) {
            @Override
            public boolean canUse() {
                return !campRole() && super.canUse();
            }
        });
        this.goalSelector.addGoal(7, new LookAtPlayerGoal(this, Player.class, 10.0f));
        this.goalSelector.addGoal(8, new RandomLookAroundGoal(this));
        this.targetSelector.addGoal(1, new HurtByTargetGoal(this).setAlertOthers(TccEntity.class));
        this.targetSelector.addGoal(2, new NearestAttackableTargetGoal<>(this, Player.class, 10, true, false,
                (target, level) -> captive == null && target instanceof ServerPlayer sp && TccRaids.canHunt(this, sp)));
    }

    private static boolean isIronGolem(Entity e) {
        return e != null && "iron_golem".equals(net.minecraft.core.registries.BuiltInRegistries.ENTITY_TYPE.getKey(e.getType()).getPath());
    }

    @Override
    public boolean doHurtTarget(ServerLevel level, Entity target) {
        if (target instanceof ServerPlayer sp && com.bpla.threat.tcc.CampWorld.isCamp(level)) {
            com.bpla.threat.tcc.TccCamp.onHitPlayer(this, sp);           // охрана не бьёт — задерживает
            com.bpla.threat.tcc.Swing.main(this);
            return true;
        }
        if (target instanceof ServerPlayer sp) {
            // игрока бьют, но не убивают: слабый удар (до двух сердец остаётся всегда), дальше — задержание
            com.bpla.threat.tcc.Swing.main(this);
            if (sp.getHealth() > 5f) sp.hurtServer(level, this.damageSources().mobAttack(this), isCommander() ? 1.5f : 2.0f);
            Vec3 k = sp.position().subtract(this.position()).normalize();
            sp.push(k.x * 0.3, 0.12, k.z * 0.3);
            sp.connection.send(new net.minecraft.network.protocol.game.ClientboundSetEntityMotionPacket(sp));
            TccRaids.onHitPlayer(this, sp);
            return true;
        }
        // железного голема бьют толпой и всерьёз (дубинки/мечи), иначе один голем разгоняет всю облаву без потерь
        if (isIronGolem(target) && target instanceof LivingEntity g) {
            float dmg = (float) this.getAttributeValue(Attributes.ATTACK_DAMAGE) + 4.0f;
            return g.hurtServer(level, this.damageSources().mobAttack(this), dmg);
        }
        boolean ok = super.doHurtTarget(level, target);
        if (ok && target instanceof ProtesterEntity p) ProtesterEntity.rallyAgainst(level, p, this);
        return ok;
    }

    @Override
    public boolean hurtServer(ServerLevel level, DamageSource source, float amount) {
        if (role() == RECRUIT && source.getEntity() instanceof Player) amount *= 0.5f;
        if (isIronGolem(source.getEntity())) amount *= 0.45f;   // щит/бронежилет
        boolean ok = super.hurtServer(level, source, amount);
        if (ok && source.getEntity() instanceof ServerPlayer sp) TccRaids.onPlayerHitTcc(this, sp);
        return ok;
    }

    @Override
    public void die(DamageSource source) {
        if (sayUntil > 0) {                           // чтобы в сообщении о смерти было имя, а не последняя реплика
            sayUntil = 0;
            this.setCustomName(roleName());
            this.setCustomNameVisible(false);
        }
        super.die(source);
        if (this.level() instanceof ServerLevel level) TccRaids.onTccDeath(level, this, source);
    }

    @Override
    public void tick() {
        super.tick();
        if (this.isNoAi()) {                         // позирование (скриншоты, витрины)
            this.yBodyRot = this.getYRot();
            this.yHeadRot = this.getYRot();
        }
        if (!(this.level() instanceof ServerLevel level)) return;
        if (!equipped) {
            equipped = true;
            equip();
        }
        // реплика отзвучала (или мир сохранили посреди фразы) — над головой снова ничего
        if (!nameChecked || sayUntil > 0 && level.getGameTime() >= sayUntil) {
            nameChecked = true;
            sayUntil = 0;
            this.setCustomName(roleName());
            this.setCustomNameVisible(false);
        }
        // «осиротевший» работник облавы (облава закончилась или мир перезапущен) — уходит
        if (raidId > 0 && !TccRaids.isActive(raidId)) {
            if (++orphanTicks > 60) {
                TccRaids.releaseCaptiveOf(level, this);
                this.discard();
            }
        } else {
            orphanTicks = 0;
        }
        if (bornAt == 0) bornAt = level.getGameTime();
        // люди прошлой постройки учебки (после обстрела лагерь отстроен заново) — исчезают
        if (campGen >= 0 && campRole() && com.bpla.threat.tcc.CampWorld.isCamp(level) && campGen != com.bpla.threat.tcc.CampWorld.generation
                && this.tickCount % 20 == 0) this.discard();
        // патруль, чей беглец больше не в розыске (отсидел, пойман облавой, срок вышел), — уходит, когда никто не смотрит
        if (role() == PATROL && captive == null && this.tickCount % 40 == 0
                && (hunting == null || !com.bpla.threat.tcc.Wanted.isWanted(hunting) || level.getGameTime() - bornAt > 20 * 60 * 6)) {
            this.setTarget(null);
            if (level.getNearestPlayer(this, 24) == null) this.discard();
        }
    }

    /** Оптимизация: вдали от игроков ИИ работает реже (в учебке людей много). */
    @Override
    public void aiStep() {
        if (this.level().isClientSide()) {
            super.aiStep();
            return;
        }
        long t0 = System.nanoTime();
        aiStepLod();
        com.bpla.threat.Perf.add("tcc_ai", System.nanoTime() - t0);
    }

    private void aiStepLod() {
        if (!this.level().isClientSide() && (this.tickCount + this.getId()) % 20 == 0) {
            Player pl = this.level().getNearestPlayer(this, 80);
            aiLod = pl == null ? 2 : pl.distanceToSqr(this) > 40 * 40 ? 1 : 0;
        }
        // упрощённый ИИ вдали от игрока — только для людей учебки и патрулей; облава (5–8 человек) всегда в полную силу
        if (aiLod > 0 && raidId <= 0 && !this.level().isClientSide() && this.onGround() && this.hurtTime == 0 && this.getTarget() == null && captive == null) {
            int every = aiLod == 1 ? 3 : 10;
            if ((this.tickCount + this.getId()) % every != 0) return;
        }
        super.aiStep();
    }

    private void equip() {
        ThreadLocalRandom r = ThreadLocalRandom.current();
        for (EquipmentSlot s : EquipmentSlot.values()) this.setItemSlot(s, ItemStack.EMPTY);
        switch (role()) {
            case SHIELD -> {
                this.setItemSlot(EquipmentSlot.MAINHAND, new ItemStack(Items.STICK));
                this.setItemSlot(EquipmentSlot.OFFHAND, new ItemStack(Items.SHIELD));
            }
            case SWORD -> this.setItemSlot(EquipmentSlot.MAINHAND, new ItemStack(r.nextInt(4) == 0 ? Items.STONE_SWORD : Items.IRON_SWORD));
            case COMMANDER -> {
                this.setItemSlot(EquipmentSlot.MAINHAND, new ItemStack(Items.STICK));
                this.setItemSlot(EquipmentSlot.OFFHAND, TccRaids.summons(null));
            }
            case PATROL -> {
                this.setItemSlot(EquipmentSlot.MAINHAND, new ItemStack(r.nextBoolean() ? Items.STICK : Items.IRON_SWORD));
                if (r.nextBoolean()) this.setItemSlot(EquipmentSlot.OFFHAND, new ItemStack(Items.SHIELD));
            }
            case GUARD -> {
                this.setItemSlot(EquipmentSlot.MAINHAND, new ItemStack(Items.IRON_SWORD));
                this.setItemSlot(EquipmentSlot.HEAD, new ItemStack(Items.IRON_HELMET));
            }
            case TOWER -> this.setItemSlot(EquipmentSlot.MAINHAND, new ItemStack(Items.SPYGLASS));
            case OFFICER, DUTY -> this.setItemSlot(EquipmentSlot.MAINHAND, new ItemStack(r.nextBoolean() ? Items.PAPER : Items.BOOK));
            case COOK -> this.setItemSlot(EquipmentSlot.MAINHAND, new ItemStack(Items.BOWL));
            case DOCTOR -> this.setItemSlot(EquipmentSlot.MAINHAND, new ItemStack(Items.PAPER));
            case DRIVER -> this.setItemSlot(EquipmentSlot.MAINHAND, new ItemStack(r.nextBoolean() ? Items.IRON_INGOT : Items.AIR));
            default -> {
            }
        }
        for (EquipmentSlot s : EquipmentSlot.values()) this.setDropChance(s, 0f);   // добыча — своя (TccRaids.onTccDeath)
        this.setCustomName(roleName());
        this.setCustomNameVisible(false);
    }

    /** Имя по роли (над головой не показывается — только в сообщениях и когда человек что-то говорит). */
    public Component roleName() {
        String key = switch (role()) {
            case COMMANDER -> "entity.bpla_threat.tcc.commander";
            case GUARD, TOWER -> "entity.bpla_threat.tcc.guard";
            case RECRUIT -> "entity.bpla_threat.tcc.recruit";
            case PATROL -> "entity.bpla_threat.tcc.patrol";
            case OFFICER -> "entity.bpla_threat.tcc.officer";
            case COOK -> "entity.bpla_threat.tcc.cook";
            case DOCTOR -> "entity.bpla_threat.tcc.doctor";
            case DUTY -> "entity.bpla_threat.tcc.duty";
            case DRIVER -> "entity.bpla_threat.tcc.driver";
            default -> "entity.bpla_threat.tcc";
        };
        return Component.translatable(key);
    }

    /** Жителей не «атакуют» (только ловят) — иначе дали бы сдачи насмерть. */
    @Override
    public void setTarget(LivingEntity target) {
        if (target != null && TccRaids.isResident(target)) return;
        if (target instanceof TccEntity) return;
        int r = role();
        if (target != null && (r == RECRUIT || r == COOK || r == DOCTOR || r == OFFICER || r == DRIVER || r == TOWER)) return;   // не воюют
        boolean fresh = target instanceof net.minecraft.server.level.ServerPlayer && this.getTarget() != target;
        super.setTarget(target);
        if (fresh && r == PATROL) com.bpla.threat.tcc.TccSpeech.say(this, "patrol", (net.minecraft.server.level.ServerPlayer) target);
        if (fresh && r == GUARD && com.bpla.threat.tcc.CampWorld.isCamp(this.level())) com.bpla.threat.tcc.TccSpeech.say(this, "chase");
    }

    @Override
    public boolean removeWhenFarAway(double distance) {
        return false;
    }

    @Override
    protected SoundEvent getHurtSound(DamageSource source) {
        return SoundEvents.PLAYER_HURT;
    }

    @Override
    protected SoundEvent getDeathSound() {
        return SoundEvents.PLAYER_DEATH;
    }

    @Override
    protected SoundEvent getAmbientSound() {
        return null;
    }

    public void swingMain() {
        com.bpla.threat.tcc.Swing.main(this);
    }

    // ================= Цели =================

    /** Облава: подойти к игроку и потребовать документы (решение — в TccRaids.tickChecks). */
    static class DocCheckGoal extends Goal {
        private final TccEntity mob;
        private net.minecraft.server.level.ServerPlayer player;
        private int repath;

        DocCheckGoal(TccEntity mob) {
            this.mob = mob;
            this.setFlags(EnumSet.of(Flag.MOVE, Flag.LOOK));
        }

        @Override
        public boolean canUse() {
            if (mob.raidId <= 0 || !mob.huntsPlayers || mob.captive != null || mob.getTarget() != null || mob.tickCount % 10 != 0) return false;
            player = TccRaids.checkCandidate(mob);
            return player != null;
        }

        @Override
        public boolean canContinueToUse() {
            return player != null && mob.captive == null && mob.getTarget() == null && mob.distanceToSqr(player) < 30 * 30
                    && TccRaids.checkStillValid(mob, player);
        }

        @Override
        public boolean requiresUpdateEveryTick() {
            return true;
        }

        @Override
        public void start() {
            repath = 0;
        }

        @Override
        public void tick() {
            if (player == null) return;
            mob.getLookControl().setLookAt(player, 30f, 30f);
            double d = mob.distanceToSqr(player);
            if (d < 2.6 * 2.6) {
                mob.getNavigation().stop();
                TccRaids.beginCheck(mob, player);
            } else if (--repath <= 0) {
                repath = 10;
                mob.getNavigation().moveTo(player, TccRaids.checking(mob, player) ? 0.85 : 1.05);
            }
        }

        @Override
        public void stop() {
            player = null;
            mob.getNavigation().stop();
        }
    }

    /** Ловит взрослого жителя: подходит, пару раз бьёт (не до смерти) и берёт на поводок. */
    static class CaptureGoal extends Goal {
        private final TccEntity mob;
        private Mob villager;
        private int hitTimer, hits, needHits, giveUp;
        private boolean knocked;

        CaptureGoal(TccEntity mob) {
            this.mob = mob;
            this.setFlags(EnumSet.of(Flag.MOVE, Flag.LOOK));
        }

        @Override
        public boolean canUse() {
            if (mob.captive != null || mob.getTarget() != null || mob.getRandom().nextInt(10) != 0) return false;
            if (!(mob.level() instanceof ServerLevel level)) return false;
            villager = TccRaids.pickVillager(level, mob);
            return villager != null;
        }

        @Override
        public void start() {
            hits = 0;
            hitTimer = 20;
            giveUp = 900;
            needHits = 2 + mob.getRandom().nextInt(3);
            knocked = false;
            TccRaids.claim(villager, mob);
            mob.getNavigation().moveTo(villager, 1.1);
        }

        @Override
        public boolean canContinueToUse() {
            return villager != null && villager.isAlive() && mob.captive == null && mob.getTarget() == null && giveUp > 0
                    && TccRaids.claimedBy(villager, mob) && TccRaids.raidPhaseActive(mob);
        }

        @Override
        public boolean requiresUpdateEveryTick() {
            return true;
        }

        @Override
        public void tick() {
            if (villager == null || !villager.isAlive()) return;      // цель уже взята (goal ещё тикает до проверки)
            giveUp--;
            mob.getLookControl().setLookAt(villager, 30f, 30f);
            double d = mob.distanceToSqr(villager);
            if (!knocked && d < 5 * 5 && TccRaids.hidingIndoors(villager)) {          // спрятался в доме — «Відчиняйте!»
                knocked = true;
                mob.level().playSound(null, mob.getX(), mob.getY(), mob.getZ(), net.minecraft.sounds.SoundEvents.ZOMBIE_ATTACK_WOODEN_DOOR,
                        net.minecraft.sounds.SoundSource.HOSTILE, 0.45f, 1.3f);
                com.bpla.threat.tcc.TccSpeech.say(mob, "knock");
            }
            if (d > 2.6 * 2.6) {
                if (mob.getNavigation().isDone() || mob.tickCount % 20 == 0) mob.getNavigation().moveTo(villager, 1.1);
                return;
            }
            mob.getNavigation().stop();
            if (--hitTimer > 0) return;
            hitTimer = 30 + mob.getRandom().nextInt(16);
            ServerLevel level = (ServerLevel) mob.level();
            mob.swingMain();
            if (hits < needHits) {
                hits++;
                TccRaids.beat(level, mob, villager);
            } else {
                TccRaids.grab(level, mob, villager);
                villager = null;
            }
        }

        @Override
        public void stop() {
            if (villager != null && mob.captive == null) TccRaids.unclaim(villager, mob);
            villager = null;
            mob.getNavigation().stop();
        }
    }

    /** Ведёт пойманного (жителя или игрока) к бусу; у двери — сажает. */
    static class EscortGoal extends Goal {
        private final TccEntity mob;

        EscortGoal(TccEntity mob) {
            this.mob = mob;
            this.setFlags(EnumSet.of(Flag.MOVE, Flag.LOOK));
        }

        @Override
        public boolean canUse() {
            return mob.captive != null;
        }

        @Override
        public boolean requiresUpdateEveryTick() {
            return true;
        }

        @Override
        public void tick() {
            if (!(mob.level() instanceof ServerLevel level) || mob.captive == null) return;
            Entity c = level.getEntity(mob.captive);
            if (c == null || !c.isAlive() || !TccRaids.stillCaptive(level, mob, c)) {
                mob.captive = null;
                return;
            }
            Vec3 door = TccRaids.doorOf(mob);
            if (door == null) return;
            double toDoor = mob.position().distanceToSqr(door);
            if (toDoor < 3.2 * 3.2 && c.distanceToSqr(door) < 4.5 * 4.5) {
                TccRaids.deliver(level, mob, c);
                mob.captive = null;
                return;
            }
            double lag = mob.distanceToSqr(c);
            if (lag > 5.5 * 5.5) {                         // пленник отстаёт — ждать и тянуть
                mob.getNavigation().stop();
                mob.getLookControl().setLookAt(c, 30f, 30f);
            } else if (mob.getNavigation().isDone() || mob.tickCount % 20 == 0) {
                mob.getNavigation().moveTo(door.x, door.y, door.z, c instanceof Player ? 0.7 : 0.85);
            }
        }

        @Override
        public void stop() {
            mob.getNavigation().stop();
        }
    }

    /** После облавы (или по команде) — вернуться к бусу и сесть в него. */
    static class ReturnToBusGoal extends Goal {
        private final TccEntity mob;

        ReturnToBusGoal(TccEntity mob) {
            this.mob = mob;
            this.setFlags(EnumSet.of(Flag.MOVE));
        }

        @Override
        public boolean canUse() {
            return mob.captive == null && TccRaids.shouldReturn(mob);
        }

        @Override
        public boolean requiresUpdateEveryTick() {
            return true;
        }

        @Override
        public void tick() {
            Vec3 door = TccRaids.doorOf(mob);
            if (door == null || mob.isRemoved()) return;
            if (mob.position().distanceToSqr(door) < 3.0 * 3.0) {
                TccRaids.board((ServerLevel) mob.level(), mob);
                return;
            }
            if (mob.getNavigation().isDone() || mob.tickCount % 30 == 0) mob.getNavigation().moveTo(door.x, door.y, door.z, 1.0);
        }
    }

    /** Распорядок учебки: идти туда, куда велит CampAI (строй, столовая, занятия, пост, патруль, койка). */
    static class CampGoal extends Goal {
        private final TccEntity mob;
        private Vec3 dest;
        private int repath;

        CampGoal(TccEntity mob) {
            this.mob = mob;
            this.setFlags(EnumSet.of(Flag.MOVE, Flag.LOOK));
        }

        @Override
        public boolean canUse() {
            return mob.campRole() && mob.getTarget() == null && mob.level() instanceof ServerLevel l && com.bpla.threat.tcc.CampWorld.isCamp(l);
        }

        @Override
        public boolean canContinueToUse() {
            return canUse();
        }

        @Override
        public boolean requiresUpdateEveryTick() {
            return true;
        }

        private Vec3 lastPos;
        private boolean arrivedHere;

        @Override
        public void tick() {
            if (--repath > 0) return;
            repath = 10 + mob.getRandom().nextInt(10);
            Vec3 nd = com.bpla.threat.tcc.CampAI.destination(mob);
            if (nd == null) return;
            double d = mob.position().distanceToSqr(nd);
            boolean changed = dest == null || dest.distanceToSqr(nd) > 2.25;
            if (d > 2.2) {
                // путь пересчитываем, только если цель сменилась, путь кончился или застрял (раньше — каждые 10–20 тиков
                // у всех 75 человек учебки: главная нагрузка на сервер в лагере)
                boolean stuck = lastPos != null && mob.position().distanceToSqr(lastPos) < 0.3;
                if (changed || mob.getNavigation().isDone() || stuck) {
                    if (mob.isSleeping()) mob.stopSleeping();
                    mob.getNavigation().moveTo(nd.x, nd.y, nd.z, com.bpla.threat.tcc.CampAI.speed(mob));
                }
                arrivedHere = false;
            } else if (!arrivedHere || changed) {
                mob.getNavigation().stop();
                com.bpla.threat.tcc.CampAI.arrived(mob, nd);
                arrivedHere = true;
            } else if (mob.tickCount % 100 < 20) {
                com.bpla.threat.tcc.CampAI.arrived(mob, nd);                    // изредка — «осмотреться», лечь на койку
            }
            dest = nd;
            lastPos = mob.position();
        }

        @Override
        public void stop() {
            mob.getNavigation().stop();
        }
    }

    public static double captureChance(TccEntity t) {
        return t.isCommander() ? 1.0 : BplaConfig.get().tccPlayerCaptureChance;
    }

    public LivingEntity self() {
        return this;
    }
}
