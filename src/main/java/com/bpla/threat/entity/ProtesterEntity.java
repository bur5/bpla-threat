package com.bpla.threat.entity;

import com.bpla.threat.Achievements;
import com.bpla.threat.BplaStats;
import com.bpla.threat.ModSounds;
import com.bpla.threat.ShelterManager;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Holder;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.core.registries.Registries;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.tags.ItemTags;
import net.minecraft.util.Mth;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.PathfinderMob;
import net.minecraft.world.entity.ai.attributes.AttributeSupplier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.ai.goal.FloatGoal;
import net.minecraft.world.entity.ai.goal.Goal;
import net.minecraft.world.entity.ai.goal.LookAtPlayerGoal;
import net.minecraft.world.entity.ai.goal.MeleeAttackGoal;
import net.minecraft.world.entity.ai.goal.PanicGoal;
import net.minecraft.world.entity.ai.goal.RandomLookAroundGoal;
import net.minecraft.world.entity.ai.goal.WaterAvoidingRandomStrollGoal;
import net.minecraft.world.entity.ai.goal.target.NearestAttackableTargetGoal;
import net.minecraft.world.entity.monster.Creeper;
import net.minecraft.world.entity.monster.Monster;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.DyeColor;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BannerPattern;
import net.minecraft.world.level.block.entity.BannerPatternLayers;
import net.minecraft.world.level.block.entity.BannerPatterns;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;

import java.util.EnumSet;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Протестующий на Майдане: тёплая одежда (8 вариантов), три роли:
 * обычный участник, самооборона (защищает лагерь от монстров), волонтёр (меняет дрова на еду).
 * Днём собираются у сцены, вечером греются у бочек с огнём, по тревоге прячутся под крышу.
 */
public class ProtesterEntity extends PathfinderMob implements net.minecraft.world.item.trading.Merchant {
    public static final int REGULAR = 0, SELF_DEFENSE = 1, VOLUNTEER = 2, TRADER = 3;
    public static final int VARIANTS = 8;

    private int role = -1;
    private BlockPos rally, fire;
    private boolean equipped;
    public int anthemCooldown;

    public ProtesterEntity(EntityType<? extends PathfinderMob> type, Level level) {
        super(type, level);
    }

    public static AttributeSupplier.Builder createAttributes() {
        return PathfinderMob.createMobAttributes()
                .add(Attributes.MAX_HEALTH, 20.0)
                .add(Attributes.MOVEMENT_SPEED, 0.3)
                .add(Attributes.ATTACK_DAMAGE, 4.0)
                .add(Attributes.FOLLOW_RANGE, 24.0);
    }

    // ================= Роль и привязки (хранятся в тегах сущности — сохраняются игрой сами) =================

    public void setupMaidan(int role, BlockPos rally, BlockPos fire) {
        this.role = role;
        this.rally = rally;
        this.fire = fire;
    }

    public int role() {
        if (role < 0) {
            int h = Math.floorMod(this.getUUID().hashCode(), 10);
            role = h < 5 ? REGULAR : h < 7 ? SELF_DEFENSE : h < 9 ? VOLUNTEER : TRADER;
        }
        return role;
    }

    public BlockPos rally() {
        return rally;
    }

    public BlockPos fire() {
        return fire;
    }

    private static long pack(BlockPos p) {
        return p == null ? Long.MIN_VALUE : p.asLong();
    }

    @Override
    protected void addAdditionalSaveData(net.minecraft.world.level.storage.ValueOutput out) {
        super.addAdditionalSaveData(out);
        out.putInt("BplaRole", role());
        out.putLong("BplaRally", pack(rally));
        out.putLong("BplaFire", pack(fire));
        out.putBoolean("BplaEquipped", equipped);
    }

    @Override
    protected void readAdditionalSaveData(net.minecraft.world.level.storage.ValueInput in) {
        super.readAdditionalSaveData(in);
        role = in.getIntOr("BplaRole", -1);
        long r = in.getLongOr("BplaRally", Long.MIN_VALUE), f = in.getLongOr("BplaFire", Long.MIN_VALUE);
        rally = r == Long.MIN_VALUE ? null : BlockPos.of(r);
        fire = f == Long.MIN_VALUE ? null : BlockPos.of(f);
        equipped = in.getBooleanOr("BplaEquipped", false);
    }

    /** Вариант одежды — по UUID (одинаков на сервере и клиенте). */
    public static int variantOf(java.util.UUID id) {
        return Math.floorMod(id.hashCode() / 10, VARIANTS);
    }

    // ================= ИИ =================

    @Override
    protected void registerGoals() {
        this.goalSelector.addGoal(0, new FloatGoal(this));
        this.goalSelector.addGoal(1, new HideGoal(this));
        this.goalSelector.addGoal(2, new MeleeAttackGoal(this, 1.15, false) {
            @Override
            public boolean canUse() {
                return role() == SELF_DEFENSE && super.canUse();
            }
        });
        this.goalSelector.addGoal(3, new PanicGoal(this, 1.4) {
            @Override
            public boolean canUse() {
                return role() != SELF_DEFENSE && super.canUse();
            }
        });
        this.goalSelector.addGoal(4, new GoToGoal(this, true));   // митинг у сцены днём
        this.goalSelector.addGoal(5, new GoToGoal(this, false));  // к огню вечером
        this.goalSelector.addGoal(6, new WaterAvoidingRandomStrollGoal(this, 0.6));
        this.goalSelector.addGoal(7, new LookAtPlayerGoal(this, Player.class, 8.0f));
        this.goalSelector.addGoal(8, new RandomLookAroundGoal(this));
        this.targetSelector.addGoal(1, new NearestAttackableTargetGoal<>(this, Monster.class, true,
                (target, level) -> role() == SELF_DEFENSE && !(target instanceof Creeper)));
    }

    /** Днём — к сцене (митинг), ночью — к бочке с огнём. */
    static class GoToGoal extends Goal {
        private final ProtesterEntity mob;
        private final boolean rallyGoal;
        private BlockPos target;
        private int timer;

        GoToGoal(ProtesterEntity mob, boolean rallyGoal) {
            this.mob = mob;
            this.rallyGoal = rallyGoal;
            this.setFlags(EnumSet.of(Flag.MOVE));
        }

        @Override
        public boolean canUse() {
            if (ShelterManager.anyAlert()) return false;
            boolean day = mob.level().isBrightOutside();
            if (rallyGoal != day) return false;
            if (mob.getRandom().nextInt(rallyGoal ? 400 : 200) != 0) return false;
            BlockPos base = rallyGoal ? mob.rally() : mob.fire();
            if (base == null) return false;
            int spread = rallyGoal ? 10 : 3;
            target = base.offset(mob.getRandom().nextInt(spread * 2 + 1) - spread, 0, mob.getRandom().nextInt(spread * 2 + 1) - spread);
            return mob.distanceToSqr(Vec3.atCenterOf(target)) > 9 && mob.distanceToSqr(Vec3.atCenterOf(target)) < 96 * 96;
        }

        @Override
        public void start() {
            timer = 600;
            mob.getNavigation().moveTo(target.getX() + 0.5, target.getY(), target.getZ() + 0.5, 0.7);
        }

        @Override
        public boolean canContinueToUse() {
            return --timer > 0 && !mob.getNavigation().isDone() && !ShelterManager.anyAlert();
        }
    }

    /** По тревоге — под крышу (ищем ближайшее место, где над головой есть перекрытие). */
    static class HideGoal extends Goal {
        private final ProtesterEntity mob;
        private Vec3 spot;

        HideGoal(ProtesterEntity mob) {
            this.mob = mob;
            this.setFlags(EnumSet.of(Flag.MOVE));
        }

        private boolean covered(int x, int y, int z) {
            return mob.level().getHeight(Heightmap.Types.MOTION_BLOCKING, x, z) > y + 2;
        }

        @Override
        public boolean canUse() {
            if (!ShelterManager.anyAlert()) return false;
            if (covered(mob.getBlockX(), mob.getBlockY(), mob.getBlockZ())) return false;
            for (int i = 0; i < 24; i++) {
                int x = mob.getBlockX() + mob.getRandom().nextInt(33) - 16;
                int z = mob.getBlockZ() + mob.getRandom().nextInt(33) - 16;
                int y = mob.getBlockY();
                if (covered(x, y, z) && mob.level().getBlockState(new BlockPos(x, y, z)).isAir()
                        && mob.level().getBlockState(new BlockPos(x, y - 1, z)).isSolid()) {
                    spot = new Vec3(x + 0.5, y, z + 0.5);
                    return true;
                }
            }
            return false;
        }

        @Override
        public void start() {
            mob.getNavigation().moveTo(spot.x, spot.y, spot.z, 1.25);
        }

        @Override
        public boolean canContinueToUse() {
            return ShelterManager.anyAlert() && !mob.getNavigation().isDone();
        }
    }

    // ================= Экипировка =================

    /** Уровень детализации ИИ: 0 — игрок рядом, 1 — далеко (ИИ раз в 4 тика), 2 — очень далеко (раз в 20 тиков). */
    private int aiLod;

    @Override
    public void aiStep() {
        // Оптимизация: дальние жители «дремлют» (ИИ и физика реже), если спокойно стоят на земле.
        if (!this.level().isClientSide() && (this.tickCount + this.getId()) % 20 == 0) {
            Player pl = this.level().getNearestPlayer(this, 96);
            aiLod = pl == null ? 2 : pl.distanceToSqr(this) > 40 * 40 ? 1 : 0;
        }
        if (aiLod > 0 && !this.level().isClientSide() && this.onGround() && !this.isInWater() && this.hurtTime == 0
                && this.getTarget() == null && this.getDeltaMovement().horizontalDistanceSqr() < 1.0e-4) {
            int every = aiLod == 1 ? 4 : 20;
            if ((this.tickCount + this.getId()) % every != 0) return;
        }
        super.aiStep();
    }

    @Override
    public void tick() {
        super.tick();
        if (!equipped && this.level() instanceof ServerLevel level) {
            equipped = true;
            equip(level);
        }
        if (anthemCooldown > 0) anthemCooldown--;
        if (tradingPlayer != null && (!tradingPlayer.isAlive() || tradingPlayer.distanceToSqr(this) > 64)) tradingPlayer = null;
        if (tradingPlayer != null) {
            this.getNavigation().stop();
            this.getLookControl().setLookAt(tradingPlayer);
        }
    }

    private void equip(ServerLevel level) {
        ThreadLocalRandom r = ThreadLocalRandom.current();
        switch (role()) {
            case SELF_DEFENSE -> {
                this.setItemSlot(EquipmentSlot.MAINHAND, new ItemStack(r.nextBoolean() ? Items.STICK : Items.WOODEN_SWORD));
                this.setItemSlot(EquipmentSlot.OFFHAND, new ItemStack(Items.SHIELD));
                if (r.nextBoolean()) this.setItemSlot(EquipmentSlot.HEAD, new ItemStack(Items.IRON_HELMET));
            }
            case TRADER -> this.setItemSlot(EquipmentSlot.MAINHAND, new ItemStack(Items.EMERALD));
            case VOLUNTEER -> this.setItemSlot(EquipmentSlot.MAINHAND, new ItemStack(r.nextBoolean() ? Items.BREAD : Items.MUSHROOM_STEW));
            default -> {
                double v = r.nextDouble();
                if (v < 0.4) this.setItemSlot(EquipmentSlot.MAINHAND, uaFlag(level));
                else if (v < 0.5) this.setItemSlot(EquipmentSlot.MAINHAND, euFlag(level));
                else if (v < 0.6) this.setItemSlot(EquipmentSlot.MAINHAND, new ItemStack(Items.TORCH));
            }
        }
        for (EquipmentSlot s : new EquipmentSlot[]{EquipmentSlot.MAINHAND, EquipmentSlot.OFFHAND, EquipmentSlot.HEAD}) {
            this.setDropChance(s, 0f);
        }
    }

    private static net.minecraft.world.item.Item item(String id) {
        return net.minecraft.core.registries.BuiltInRegistries.ITEM.getValue(net.minecraft.resources.Identifier.withDefaultNamespace(id));
    }

    private static ItemStack uaFlag(ServerLevel level) {
        ItemStack s = new ItemStack(item("yellow_banner"));
        Holder<BannerPattern> half = level.registryAccess().lookupOrThrow(Registries.BANNER_PATTERN).getOrThrow(BannerPatterns.HALF_HORIZONTAL);
        s.set(net.minecraft.core.component.DataComponents.BANNER_PATTERNS,
                new BannerPatternLayers(List.of(new BannerPatternLayers.Layer(half, DyeColor.BLUE))));
        return s;
    }

    private static ItemStack euFlag(ServerLevel level) {
        ItemStack s = new ItemStack(item("blue_banner"));
        Holder<BannerPattern> circle = level.registryAccess().lookupOrThrow(Registries.BANNER_PATTERN).getOrThrow(BannerPatterns.CIRCLE_MIDDLE);
        s.set(net.minecraft.core.component.DataComponents.BANNER_PATTERNS,
                new BannerPatternLayers(List.of(new BannerPatternLayers.Layer(circle, DyeColor.YELLOW))));
        return s;
    }

    // ================= Торговец =================

    private Player tradingPlayer;
    private net.minecraft.world.item.trading.MerchantOffers offers;
    private long lastRestock;

    private static net.minecraft.world.item.trading.MerchantOffer offer(net.minecraft.world.item.trading.ItemCost cost, ItemStack result, int uses) {
        return new net.minecraft.world.item.trading.MerchantOffer(cost, java.util.Optional.empty(), result, uses, 1, 0.05f);
    }

    private static net.minecraft.world.item.trading.ItemCost cost(net.minecraft.world.level.ItemLike item, int n) {
        return new net.minecraft.world.item.trading.ItemCost(item, n);
    }

    private net.minecraft.world.item.trading.MerchantOffers buildOffers() {
        net.minecraft.world.item.trading.MerchantOffers o = new net.minecraft.world.item.trading.MerchantOffers();
        // покупает: дрова, уголь, шерсть, еду
        o.add(offer(cost(Items.OAK_LOG, 12), new ItemStack(Items.EMERALD), 16));
        o.add(offer(cost(Items.SPRUCE_LOG, 12), new ItemStack(Items.EMERALD), 16));
        o.add(offer(cost(Items.COAL, 10), new ItemStack(Items.EMERALD), 12));
        o.add(offer(cost(net.minecraft.core.registries.BuiltInRegistries.ITEM.getValue(net.minecraft.resources.Identifier.withDefaultNamespace("white_wool")), 8), new ItemStack(Items.EMERALD), 12));
        o.add(offer(cost(Items.BREAD, 6), new ItemStack(Items.EMERALD), 12));
        // продаёт
        o.add(offer(cost(Items.EMERALD, 1), new ItemStack(Items.BREAD, 4), 16));
        o.add(offer(cost(Items.EMERALD, 1), new ItemStack(Items.MUSHROOM_STEW, 1), 12));
        o.add(offer(cost(Items.EMERALD, 2), new ItemStack(Items.LEATHER_CHESTPLATE), 6));
        o.add(offer(cost(Items.EMERALD, 1), new ItemStack(Items.LEATHER_HELMET), 6));
        o.add(offer(cost(Items.EMERALD, 2), net.minecraft.world.item.alchemy.PotionContents.createItemStack(Items.POTION,
                net.minecraft.world.item.alchemy.Potions.HEALING), 6));
        o.add(offer(cost(Items.EMERALD, 3), new ItemStack(Items.SHIELD), 4));
        o.add(offer(cost(Items.EMERALD, 2), new ItemStack(com.bpla.threat.ModItems.MOLOTOV, 2), 8));
        o.add(offer(cost(Items.OAK_LOG, 16), new ItemStack(com.bpla.threat.ModItems.MOLOTOV, 1), 8));
        o.add(offer(cost(Items.EMERALD, 1), new ItemStack(Items.FIREWORK_ROCKET, 3), 8));
        return o;
    }

    @Override
    public void setTradingPlayer(Player player) {
        this.tradingPlayer = player;
    }

    @Override
    public boolean stillValid(Player player) {
        return this.tradingPlayer == player && this.isAlive() && player.distanceToSqr(this) <= 64.0;
    }

    @Override
    public Player getTradingPlayer() {
        return tradingPlayer;
    }

    @Override
    public net.minecraft.world.item.trading.MerchantOffers getOffers() {
        if (offers == null) offers = buildOffers();
        return offers;
    }

    @Override
    public void overrideOffers(net.minecraft.world.item.trading.MerchantOffers o) {
        this.offers = o;
    }

    @Override
    public void notifyTrade(net.minecraft.world.item.trading.MerchantOffer offer) {
        offer.increaseUses();
        this.playSound(ModSounds.PROTESTER_SHOUT, 1.0f, 1.1f);
    }

    @Override
    public void notifyTradeUpdated(ItemStack stack) {
    }

    @Override
    public int getVillagerXp() {
        return 0;
    }

    @Override
    public void overrideXp(int xp) {
    }

    @Override
    public boolean showProgressBar() {
        return false;
    }

    @Override
    public SoundEvent getNotifyTradeSound() {
        return ModSounds.PROTESTER_SHOUT;
    }

    @Override
    public boolean isClientSide() {
        return this.level().isClientSide();
    }

    // ================= Волонтёр: дрова → еда =================

    @Override
    protected InteractionResult mobInteract(Player player, InteractionHand hand) {
        ItemStack held = player.getItemInHand(hand);
        if (role() == TRADER && this.isAlive() && tradingPlayer == null) {
            if (this.level() instanceof ServerLevel level) {
                long day = level.getGameTime() / 24000L;
                if (day != lastRestock) {           // раз в игровой день — новый товар
                    lastRestock = day;
                    getOffers().forEach(net.minecraft.world.item.trading.MerchantOffer::resetUses);
                }
                this.setTradingPlayer(player);
                this.openTradingScreen(player, net.minecraft.network.chat.Component.translatable("bpla.protester.trader"), 1);
            }
            return InteractionResult.SUCCESS;
        }
        if (role() != VOLUNTEER || !held.is(ItemTags.LOGS)) return super.mobInteract(player, hand);
        if (this.level() instanceof ServerLevel level) {
            if (!player.getAbilities().instabuild) held.shrink(1);
            ItemStack[] gifts = {new ItemStack(Items.BREAD, 2), new ItemStack(Items.MUSHROOM_STEW), new ItemStack(Items.BAKED_POTATO, 3),
                    new ItemStack(Items.COOKED_BEEF), new ItemStack(Items.HONEY_BOTTLE), new ItemStack(Items.COOKIE, 4)};
            ItemStack gift = gifts[ThreadLocalRandom.current().nextInt(gifts.length)];
            if (!player.getInventory().add(gift)) level.addFreshEntity(new net.minecraft.world.entity.item.ItemEntity(level, player.getX(), player.getY(), player.getZ(), gift));
            level.sendParticles(ParticleTypes.HEART, this.getX(), this.getY() + 2.1, this.getZ(), 3, 0.3, 0.2, 0.3, 0);
            this.playSound(ModSounds.PROTESTER_SHOUT, 1.0f, 1.1f);
            if (player instanceof ServerPlayer sp) {
                BplaStats.player(sp).volunteer++;
                Achievements.award(sp, "volunteer");
            }
        }
        return InteractionResult.SUCCESS;
    }

    // ================= Звуки и прочее =================

    @Override
    protected SoundEvent getAmbientSound() {
        // Своих «бормотаний» у людей нет: фон толпы — один тихий источник на площади (MaidanLife.crowdAmbience)
        return null;
    }

    @Override
    public int getAmbientSoundInterval() {
        return 100000;
    }

    @Override
    protected SoundEvent getHurtSound(DamageSource source) {
        return ModSounds.PROTESTER_HURT;
    }

    @Override
    protected SoundEvent getDeathSound() {
        return ModSounds.PROTESTER_DEATH;
    }

    @Override
    public boolean removeWhenFarAway(double distance) {
        return false;
    }

    public boolean isUnderOpenSky() {
        int top = this.level().getHeight(Heightmap.Types.MOTION_BLOCKING, Mth.floor(this.getX()), Mth.floor(this.getZ()));
        return Mth.floor(this.getEyeY()) >= top;
    }

    public LivingEntity self() {
        return this;
    }
}
