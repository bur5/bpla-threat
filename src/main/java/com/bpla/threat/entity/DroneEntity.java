package com.bpla.threat.entity;

import com.bpla.threat.AirDefense;
import com.bpla.threat.BplaConfig;
import com.bpla.threat.BplaStats;
import com.bpla.threat.Effects;
import com.bpla.threat.ThreatManager;
import com.bpla.threat.ModSounds;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.util.Mth;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.ai.village.poi.PoiManager;
import net.minecraft.world.entity.ai.village.poi.PoiTypes;
import net.minecraft.world.entity.monster.Creeper;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;

import java.util.List;
import java.util.Set;
import java.util.concurrent.ThreadLocalRandom;

/**
 * БПЛА: наследник крипера (здоровье, дроп, сила взрыва как у крипера).
 *
 * Цели по приоритету: 1) игрок, 2) постройки и жители, 3) редко — любые мобы.
 * Режимы полёта:
 *  - SHAHED (по умолчанию): летит высоко, над целью заходит в крутое пикирование
 *    почти по прямой и взрывается при ударе — как «Шахед»/«Герань».
 *  - FPV: догоняет цель на малой высоте, подлетает вплотную, шипит 1.5 сек и взрывается — как крипер.
 */
public class DroneEntity extends Creeper {
    private enum Kind { PLAYER, BUILDING, MOB }

    /** Игрок, к которому летит налёт (дроны волн). Цели ищутся вокруг него, а не вокруг точки появления дрона. */
    private java.util.UUID homePlayer;
    /** Цель — просто точка на земле/дерево (низший приоритет), без проверки «постройка ли это». */
    private boolean groundTarget;

    public void setHomePlayer(Player p) {
        this.homePlayer = p == null ? null : p.getUUID();
    }

    private Vec3 waypoint;
    private int waypointTimer;
    private int targetCheckTimer;

    /** Цель-блок (постройка). Если null — цель берётся из getTarget(). */
    private BlockPos blockTarget;
    /** Цель-техника из модов (корабли, лодки, транспорт) — это не живые существа. */
    private Entity vehicleTarget;
    /** blockTarget — это раздатчик ПВО. */
    private boolean aaTarget;
    /** Сам взорвался (удар) — не считать сбитым. */
    private boolean detonating;
    private boolean shotByAA;
    private boolean counted;
    /** Шахед уже в пикировании: точка удара зафиксирована. */
    private boolean diving;
    private Vec3 diveAim;

    /** Длина песни в тиках (22.9 сек). */
    private static final int SONG_TICKS = 460;
    private final boolean hasSong;

    public DroneEntity(EntityType<? extends Creeper> type, Level level) {
        super(type, level);
        this.setNoGravity(true);
        this.hasSong = ThreadLocalRandom.current().nextDouble() < BplaConfig.get().songChancePerDrone;
    }

    @Override
    protected void registerGoals() {
    }

    // ================= Открытое небо =================

    public static boolean isExposed(Level level, Entity e) {
        return roofDepth(level, e) == 0;
    }

    private static int surfaceY(Level level, double x, double z) {
        return level.getHeight(Heightmap.Types.MOTION_BLOCKING, Mth.floor(x), Mth.floor(z));
    }

    /** Сколько блоков от глаз до верхнего блока над головой (0 — открытое небо). */
    private static int roofDepth(Level level, Entity e) {
        int top = surfaceY(level, e.getX(), e.getZ());
        return Math.max(0, top - Mth.floor(e.getEyeY()));
    }

    // ================= Громоотвод = РЭБ =================

    public static boolean nearLightningRod(ServerLevel level, BlockPos pos) {
        int r = BplaConfig.get().lightningRodRadius;
        if (r <= 0) return false;
        return level.getPoiManager()
                .findClosest(h -> h.is(PoiTypes.LIGHTNING_ROD), pos, r, PoiManager.Occupancy.ANY)
                .isPresent();
    }

    // ================= Выбор целей =================

    private static boolean isVillagerLike(Entity e) {
        String path = BuiltInRegistries.ENTITY_TYPE.getKey(e.getType()).getPath();
        return path.equals("villager") || path.equals("wandering_trader");
    }

    /** Блоки, которые почти всегда поставлены игроком или жителями: значит, это постройка. */
    private static final String[] BUILDING_WORDS = {
            "planks", "brick", "glass", "concrete", "door", "stairs", "slab", "wool", "carpet",
            "_bed", "chest", "barrel", "furnace", "smoker", "crafting_table", "bookshelf", "fence",
            "_wall", "lantern", "smooth_stone", "polished", "cut_", "chiseled", "quartz_block",
            "glazed_terracotta", "hay_block", "bell", "anvil", "lectern", "composter", "cobblestone",
            "stripped_", "copper_block", "torch", "campfire", "shingles", "tiles"
    };
    private static final Set<String> NOT_BUILDING = Set.of("mossy_cobblestone", "infested_cobblestone");

    /** Слова в названиях природных блоков: такие блоки из модов постройкой не считаются. */
    private static final String[] NATURAL_WORDS = {
            "leaves", "log", "_wood", "grass", "dirt", "sand", "gravel", "_ore", "flower", "sapling", "mushroom",
            "vine", "moss", "snow", "ice", "clay", "mud", "root", "bush", "fern", "reed", "coral", "kelp", "crop",
            "berry", "plant", "water", "lava", "stone", "deepslate", "basalt", "tuff", "calcite", "granite",
            "diorite", "andesite", "rock", "soil", "farmland", "petal", "lily", "cactus", "bamboo", "pumpkin", "melon"
    };

    /** Постройка ли это: обычные «строительные» блоки (из любого мода), блоки модов, блоки внутри сгенерированных структур. */
    public static boolean isBuildingBlock(ServerLevel level, BlockPos pos, BlockState state) {
        if (state.isAir() || !state.getFluidState().isEmpty()) return false;
        BplaConfig cfg = BplaConfig.get();
        var id = BuiltInRegistries.BLOCK.getKey(state.getBlock());
        String full = id.toString(), path = id.getPath();

        for (String w : cfg.extraBuildingBlocks) if (!w.isBlank() && full.contains(w)) return true;
        if (NOT_BUILDING.contains(path) || path.contains("infested") || path.endsWith("_ore")) return false;
        for (String w : BUILDING_WORDS) if (path.contains(w)) return true;

        // блоки модов (кроме природных: листва, камень, руды, растения...)
        if (cfg.modBlocksCountAsBuildings && !id.getNamespace().equals("minecraft")) {
            boolean natural = false;
            for (String w : NATURAL_WORDS) if (path.contains(w)) { natural = true; break; }
            if (!natural) return true;
        }
        // сгенерированные постройки (деревни, замки, здания из модов на структуры)
        if (cfg.structuresCountAsBuildings
                && level.structureManager().getStructureWithPieceAt(pos, h -> true).isValid()) {
            return true;
        }
        return false;
    }

    /** Корабли, лодки и техника из модов (по названию типа сущности). */
    private static boolean isVehicleTarget(Entity e) {
        if (e instanceof LivingEntity || !e.isAlive()) return false;
        BplaConfig cfg = BplaConfig.get();
        var id = BuiltInRegistries.ENTITY_TYPE.getKey(e.getType());
        if (id.getNamespace().equals("minecraft") && !cfg.vanillaBoatsAreTargets) return false;
        String full = id.toString();
        for (String w : cfg.vehicleKeywords) if (!w.isBlank() && full.contains(w)) return true;
        return false;
    }

    /** Можно ли атаковать это существо: живое, под открытым небом (или под неглубокой крышей), не под защитой громоотвода. */
    private boolean isValidEntityTarget(Entity e) {
        if (!(e instanceof LivingEntity le) || !le.isAlive() || e instanceof DroneEntity) return false;
        if (!(this.level() instanceof ServerLevel level)) return false;
        if (e instanceof Player p) {
            if (p.isCreative() || p.isSpectator()) return false;
        } else if (!(e instanceof Mob) && !AirDefense.isDecoy(e)) {
            return false; // стойки для брони без брони и т.п.
        }
        if (com.bpla.threat.shelter.VillageShelters.inside(e)) return false;   // в деревенском укрытии его не достать
        BplaConfig cfg = BplaConfig.get();
        if (e.distanceToSqr(this) > cfg.detectRange * cfg.detectRange * 2.25) return false;
        int depth = roofDepth(level, e);
        boolean reachable = depth == 0 || (cfg.attackSheltered && depth <= cfg.shelterMaxDepth);
        return reachable && !nearLightningRod(level, e.blockPosition());
    }

    private boolean isValidBlockTarget(ServerLevel level, BlockPos pos) {
        if (!level.isLoaded(pos) || nearLightningRod(level, pos)) return false;
        if (aaTarget) return level.getBlockState(pos).is(Blocks.DISPENSER);
        if (groundTarget) return true;
        return isBuildingBlock(level, pos, level.getBlockState(pos));
    }

    private boolean isValidVehicleTarget(ServerLevel level, Entity e) {
        BplaConfig cfg = BplaConfig.get();
        return isVehicleTarget(e)
                && e.distanceToSqr(this) < cfg.detectRange * cfg.detectRange * 2.25
                && roofDepth(level, e) == 0
                && !nearLightningRod(level, e.blockPosition());
    }

    /** Центр поиска целей: игрок налёта (если он в игре и в этом мире), иначе сам дрон. */
    private Vec3 searchCenter(ServerLevel level) {
        Player hp = homePlayer == null ? null : level.getPlayerByUUID(homePlayer);
        if (hp != null && hp.isAlive() && hp.distanceToSqr(this) < 300 * 300) return hp.position();
        return this.position();
    }

    private void pickTarget(ServerLevel level, BplaConfig cfg) {
        ThreadLocalRandom r = ThreadLocalRandom.current();
        Vec3 c = searchCenter(level);
        // Шахеды охотятся на ПВО, которое себя «засветило» выстрелами
        if (r.nextDouble() < cfg.targetWeightAA) {
            BlockPos aa = AirDefense.findActiveAirDefense(level, c, cfg.detectRange * 1.5);
            if (aa != null && !nearLightningRod(level, aa)) {
                setBlockTarget(aa);
                this.aaTarget = true;
                return;
            }
        }
        double total = cfg.targetWeightPlayer + cfg.targetWeightBuildings + cfg.targetWeightMobs;
        double roll = r.nextDouble() * Math.max(total, 0.0001);
        Kind[] order;
        if (roll < cfg.targetWeightPlayer) order = new Kind[]{Kind.PLAYER, Kind.BUILDING, Kind.MOB};
        else if (roll < cfg.targetWeightPlayer + cfg.targetWeightBuildings) order = new Kind[]{Kind.BUILDING, Kind.PLAYER, Kind.MOB};
        else order = new Kind[]{Kind.MOB, Kind.BUILDING, Kind.PLAYER};

        for (Kind k : order) {
            switch (k) {
                case PLAYER -> {
                    Player hp = homePlayer == null ? null : level.getPlayerByUUID(homePlayer);
                    Player p = hp != null && isValidEntityTarget(hp) ? hp
                            : level.getNearestPlayer(c.x, c.y, c.z, cfg.detectRange, this::isValidEntityTarget);
                    if (p != null) {
                        // ложная цель рядом с игроком (стойка в броне) перетягивает часть дронов
                        LivingEntity decoy = AirDefense.findDecoy(level, p.position(), cfg);
                        if (decoy != null && !nearLightningRod(level, decoy.blockPosition()) && r.nextDouble() < cfg.decoyChance) {
                            setEntityTarget(decoy);
                            return;
                        }
                        setEntityTarget(p);
                        return;
                    }
                }
                case BUILDING -> {
                    // жители, корабли/техника из модов или блоки построек — случайно из того, что нашлось
                    var box = new net.minecraft.world.phys.AABB(c, c).inflate(cfg.buildingSearchRadius, 64, cfg.buildingSearchRadius);
                    List<LivingEntity> villagers = level.getEntitiesOfClass(LivingEntity.class, box,
                            e -> isVillagerLike(e) && isValidEntityTarget(e));
                    List<Entity> vehicles = level.getEntities((Entity) null, box, e -> isValidVehicleTarget(level, e));
                    BlockPos block = findBuildingBlock(level, c, cfg);
                    java.util.ArrayList<Runnable> options = new java.util.ArrayList<>();
                    if (!villagers.isEmpty()) options.add(() -> setEntityTarget(villagers.get(r.nextInt(villagers.size()))));
                    if (!vehicles.isEmpty()) options.add(() -> setVehicleTarget(vehicles.get(r.nextInt(vehicles.size()))));
                    if (block != null) { options.add(() -> setBlockTarget(block)); options.add(() -> setBlockTarget(block)); }
                    if (!options.isEmpty()) { options.get(r.nextInt(options.size())).run(); return; }
                }
                case MOB -> {
                    // остальное: мобы и животные, а если их нет — деревья/земля рядом с игроком
                    List<LivingEntity> mobs = level.getEntitiesOfClass(LivingEntity.class,
                            new net.minecraft.world.phys.AABB(c, c).inflate(cfg.detectRange * 0.6, 64, cfg.detectRange * 0.6),
                            e -> !(e instanceof Player) && !isVillagerLike(e) && isValidEntityTarget(e));
                    if (!mobs.isEmpty()) { setEntityTarget(mobs.get(r.nextInt(mobs.size()))); return; }
                    double a = r.nextDouble(Math.PI * 2), d = r.nextDouble(8, 40);
                    int gx = Mth.floor(c.x + Math.cos(a) * d), gz = Mth.floor(c.z + Math.sin(a) * d);
                    BlockPos g = new BlockPos(gx, surfaceY(level, gx, gz) - 1, gz);
                    if (level.isLoaded(g) && !nearLightningRod(level, g)) {
                        setBlockTarget(g);
                        this.groundTarget = true;
                        return;
                    }
                }
            }
        }
    }

    /** Случайные столбцы вокруг точки: верхний блок — часть постройки? */
    private BlockPos findBuildingBlock(ServerLevel level, Vec3 c, BplaConfig cfg) {
        ThreadLocalRandom r = ThreadLocalRandom.current();
        int rad = Math.max(8, cfg.buildingSearchRadius);
        for (int i = 0; i < 64; i++) {
            int x = Mth.floor(c.x) + r.nextInt(-rad, rad + 1);
            int z = Mth.floor(c.z) + r.nextInt(-rad, rad + 1);
            BlockPos probe = new BlockPos(x, Mth.floor(c.y), z);
            if (!level.isLoaded(probe)) continue;
            BlockPos top = new BlockPos(x, surfaceY(level, x, z) - 1, z);
            if (isValidBlockTarget(level, top)) return top;
        }
        return null;
    }

    private void setEntityTarget(LivingEntity e) {
        this.groundTarget = false;
        this.aaTarget = false;
        this.blockTarget = null;
        this.vehicleTarget = null;
        this.setTarget(e);
    }

    private void setBlockTarget(BlockPos pos) {
        this.groundTarget = false;
        this.aaTarget = false;
        this.setTarget(null);
        this.vehicleTarget = null;
        this.blockTarget = pos;
    }

    private void setVehicleTarget(Entity e) {
        this.groundTarget = false;
        this.aaTarget = false;
        this.setTarget(null);
        this.blockTarget = null;
        this.vehicleTarget = e;
    }

    private boolean hasTarget() {
        return this.getTarget() != null || this.blockTarget != null || this.vehicleTarget != null;
    }

    /** Точка удара по текущей цели. */
    private Vec3 currentAim(Level level) {
        if (blockTarget != null) return Vec3.atCenterOf(blockTarget).add(0, 0.5, 0);
        if (vehicleTarget != null) return vehicleTarget.position().add(0, vehicleTarget.getBbHeight() * 0.5, 0);
        LivingEntity t = this.getTarget();
        if (t == null) return null;
        if (roofDepth(level, t) == 0) return new Vec3(t.getX(), t.getY() + t.getBbHeight() * 0.5, t.getZ());
        return new Vec3(t.getX(), surfaceY(level, t.getX(), t.getZ()) + 0.2, t.getZ()); // в крышу над целью
    }

    // ================= Подавление =================

    private boolean jammed;
    private int jamCheckTimer;
    /** Сторож застревания: дрон, который упёрся в дерево/стену и не может двигаться, взрывается. */
    private Vec3 stuckRef;
    private int stuckTimer;
    private int blockedTicks;

    private void jammedTick(ServerLevel level) {
        this.setTarget(null);
        this.blockTarget = null;
        this.vehicleTarget = null;
        this.setNoGravity(false);
        this.setYRot(this.getYRot() + 25f);
        this.yBodyRot = this.getYRot();
        this.setXRot(60f);
        if (this.onGround() || this.isInWater() || this.horizontalCollision) {
            if (BplaConfig.get().jammedDronesExplode) detonate(level);
            else this.kill(level);
        }
    }

    /** Взорваться прямо здесь (проверка прочности укрытий). */
    public void blast(ServerLevel level) {
        detonate(level);
    }

    /** Мгновенный взрыв при ударе (режим Шахед). Сила и разрушения как у крипера. */
    private void detonate(ServerLevel level) {
        if (!this.isAlive()) return;
        this.detonating = true;
        BplaConfig cfg = BplaConfig.get();
        float power = (float) cfg.explosionPower * (this.isPowered() ? 2f : 1f);
        double x = this.getX(), y = this.getY(), z = this.getZ();
        Vec3 c = this.position();
        // антидроновая сетка: дрон рвётся на сетке, постройка под ней цела
        java.util.List<BlockPos> net = cfg.netsEnabled ? netBlocksNear(level, this.blockPosition()) : java.util.List.of();
        if (!net.isEmpty()) {
            if (cfg.debug) com.bpla.threat.BplaThreat.LOG.info("[NET] дрон взорвался на сетке ({} блоков) в {}", net.size(), this.blockPosition().toShortString());
            com.bpla.threat.Restore.guard(level, c, 4, () -> {
                level.explode(this, x, y, z, power * 0.6f, Level.ExplosionInteraction.NONE);
                for (BlockPos p : net) if (p.distSqr(this.blockPosition()) <= 4) level.destroyBlock(p, false);
            });
            BplaStats.onDroneCaughtByNet(level, c);
            this.discard();
            return;
        }
        com.bpla.threat.Restore.guard(level, c, power * 2.0 + 2, () ->
                level.explode(this, null, com.bpla.threat.shelter.ShelterBlastShield.at(level, x, y, z), x, y, z, power, false, Level.ExplosionInteraction.MOB));
        this.discard();
    }

    /** Блок антидроновой сетки: цепи, решётки, паутина, сетки из модов. */
    public static boolean isNetBlock(BlockState st) {
        if (st.isAir()) return false;
        String id = BuiltInRegistries.BLOCK.getKey(st.getBlock()).getPath();
        if (id.contains("nether")) return false;
        return id.equals("cobweb") || id.endsWith("chain") || id.endsWith("_bars") || id.equals("iron_bars")
                || id.endsWith("_net") || id.equals("net") || id.contains("netting") || id.contains("mesh");
    }

    /** Блоки сетки в кубе 5x5x5 вокруг дрона. */
    private static java.util.List<BlockPos> netBlocksNear(ServerLevel level, BlockPos at) {
        java.util.List<BlockPos> out = new java.util.ArrayList<>();
        for (BlockPos p : BlockPos.betweenClosed(at.offset(-2, -2, -2), at.offset(2, 2, 2))) {
            if (isNetBlock(level.getBlockState(p))) out.add(p.immutable());
        }
        return out;
    }

    // ================= Тик =================

    @Override
    public void tick() {
        super.tick(); // ванильный фитиль (режим FPV)
        if (!this.isAlive() || !(this.level() instanceof ServerLevel level)) return;
        BplaConfig cfg = BplaConfig.get();
        boolean shahed = !"FPV".equalsIgnoreCase(cfg.flightMode);
        if (!counted) {
            counted = true;
            ThreatManager.onDroneAppeared();
        }

        // громоотвод
        if (!jammed && !this.isIgnited() && --jamCheckTimer <= 0) {
            jamCheckTimer = 10;
            if (nearLightningRod(level, this.blockPosition())) {
                jammed = true;
                this.playSound(ModSounds.DRONE_HURT, 2.0f, 0.6f);
                BplaStats.onDroneJammed(level, this.position());
            }
        }
        if (jammed) {
            if (!this.isIgnited()) jammedTick(level);
            return;
        }

        this.resetFallDistance();
        if (cfg.songEnabled && hasSong && this.tickCount % SONG_TICKS == 10) {
            playFollowingSound(level, ModSounds.DRONE_SONG, (float) (cfg.songRange / 16.0), 1.0f);
        }
        if (this.tickCount % 40 == 0) {
            playFollowingSound(level, ModSounds.DRONE_BUZZ, (float) (cfg.engineSoundRange / 16.0), 0.97f + this.random.nextFloat() * 0.06f);
        }

        // проверка и выбор цели
        if (--targetCheckTimer <= 0) {
            targetCheckTimer = 10;
            if (!diving && !this.isIgnited()) {
                if (this.getTarget() != null && !isValidEntityTarget(this.getTarget())) this.setTarget(null);
                if (blockTarget != null && !isValidBlockTarget(level, blockTarget)) blockTarget = null;
                if (vehicleTarget != null && !isValidVehicleTarget(level, vehicleTarget)) vehicleTarget = null;
            }
            if (!hasTarget() && !diving) pickTarget(level, cfg);
        }

        Vec3 pos = this.position();
        Vec3 desired;
        Vec3 aim = currentAim(level);

        if (diving) {
            // Шахед в пикировании: летит в зафиксированную точку, слегка доворачивая за движущейся целью
            if (aim != null) diveAim = diveAim.lerp(aim, 0.08);
            desired = diveAim.subtract(pos).normalize().scale(cfg.diveSpeed);
            if (pos.distanceTo(diveAim) < 1.5 || this.horizontalCollision || this.verticalCollision || this.onGround()) {
                detonate(level);
                return;
            }
        } else if (aim != null) {
            double dx = aim.x - pos.x, dz = aim.z - pos.z;
            double horiz = Math.sqrt(dx * dx + dz * dz);
            double dist = pos.distanceTo(aim);
            if (horiz > cfg.diveDistance && !this.isIgnited()) {
                double cruiseY = cruiseAltitude(level, pos, dx / Math.max(horiz, 0.001), dz / Math.max(horiz, 0.001), aim.y, cfg);
                desired = new Vec3(dx, cruiseY - pos.y, dz).normalize().scale(cfg.cruiseSpeed);
            } else if (shahed) {
                diving = true; // заход на цель
                diveAim = aim;
                desired = aim.subtract(pos).normalize().scale(cfg.diveSpeed);
            } else {
                // FPV: преследует, вплотную — фитиль как у крипера
                double speed = this.isIgnited() ? cfg.diveSpeed * 0.6 : cfg.diveSpeed;
                desired = aim.subtract(pos).normalize().scale(speed);
                if (!this.isIgnited() && (dist < cfg.igniteDistance || this.horizontalCollision || this.verticalCollision)) {
                    this.ignite();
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

        if (this.horizontalCollision && !this.isIgnited() && !diving) {
            desired = desired.add(0, 0.3, 0);
        }
        // застрял в кроне дерева/в стене: долго упирается или почти не сдвигается — подрыв на месте
        if (this.horizontalCollision || this.verticalCollision && !this.onGround() || this.isInWall()) blockedTicks++;
        else blockedTicks = Math.max(0, blockedTicks - 2);
        if (++stuckTimer >= 40) {
            stuckTimer = 0;
            boolean barelyMoved = stuckRef != null && stuckRef.distanceTo(pos) < 1.5;
            stuckRef = pos;
            if (barelyMoved && (hasTarget() || diving)) {
                if (cfg.debug) com.bpla.threat.BplaThreat.LOG.info("[DRONE] застрял в {} — подрыв", this.blockPosition().toShortString());
                detonate(level);
                return;
            }
        }
        if (blockedTicks > 30) {
            if (cfg.debug) com.bpla.threat.BplaThreat.LOG.info("[DRONE] упёрся в препятствие в {} — подрыв", this.blockPosition().toShortString());
            detonate(level);
            return;
        }

        // инерция: в пикировании дрон резче слушается руля
        double k = diving ? 0.35 : 0.2;
        Vec3 vel = this.getDeltaMovement().scale(1 - k).add(desired.scale(k));
        this.setDeltaMovement(vel);

        double hv = Math.sqrt(vel.x * vel.x + vel.z * vel.z);
        if (hv > 0.01) {
            float yaw = (float) (Mth.atan2(vel.z, vel.x) * Mth.RAD_TO_DEG) - 90.0f;
            float newYaw = Mth.rotLerp(0.3f, this.getYRot(), yaw);
            this.setYRot(newYaw);
            this.yBodyRot = newYaw;
            this.setYHeadRot(newYaw);
        }
        float pitch = (float) (-Mth.atan2(vel.y, Math.max(hv, 0.001)) * Mth.RAD_TO_DEG);
        this.setXRot(Mth.clamp(pitch, -60f, 85f));
    }

    private static double cruiseAltitude(Level level, Vec3 pos, double dirX, double dirZ, double targetY, BplaConfig cfg) {
        int here = surfaceY(level, pos.x, pos.z);
        int ahead = surfaceY(level, pos.x + dirX * 6, pos.z + dirZ * 6);
        double base = Math.max(Math.max(here, ahead), targetY);
        return Math.min(base + cfg.cruiseHeight, level.getMaxY() - 2);
    }

    // ================= Сбит / подавлен =================

    public boolean isJammed() {
        return jammed;
    }

    /** Попадание зенитной ракеты. */
    public void shotDownByAirDefense(ServerLevel level) {
        this.shotByAA = true;
        this.kill(level);
    }

    @Override
    public void die(DamageSource source) {
        super.die(source);
        if (!(this.level() instanceof ServerLevel level) || detonating) return;
        boolean aa = shotByAA || AirDefense.isAAProjectile(source.getDirectEntity());
        Player killer = source.getEntity() instanceof Player p ? p : null;
        boolean airborne = this.getY() - surfaceY(level, this.getX(), this.getZ()) > 3;
        if (airborne && !jammed) Effects.airBurst(level, this.position(), true, 1.0f);
        BplaStats.onDroneDown(level, this.position(), killer, aa, jammed);
        ThreatManager.onDroneDown(level, aa, jammed);
    }

    // ================= Звуки =================

    /** Звук, который летит вместе с дроном (а не остаётся в точке, где начал играть). */
    private void playFollowingSound(ServerLevel level, SoundEvent sound, float volume, float pitch) {
        level.playSeededSound(null, this, BuiltInRegistries.SOUND_EVENT.wrapAsHolder(sound),
                this.getSoundSource(), volume, pitch, this.random.nextLong());
    }

    @Override
    protected SoundEvent getHurtSound(DamageSource source) {
        return ModSounds.DRONE_HURT;
    }

    @Override
    protected SoundEvent getDeathSound() {
        return ModSounds.DRONE_DEATH;
    }
}
