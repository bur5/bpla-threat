package com.bpla.threat;

import com.bpla.threat.entity.DroneEntity;
import com.bpla.threat.entity.MissileEntity;
import net.minecraft.core.BlockPos;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.projectile.FireworkRocketEntity;
import net.minecraft.world.entity.projectile.arrow.AbstractArrow;
import net.minecraft.world.entity.projectile.arrow.Arrow;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.DispenserBlockEntity;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ThreadLocalRandom;

/**
 * ПВО: обычный раздатчик под открытым небом сам стреляет по дронам и ракетам.
 * Стрелы — ближе и дешевле, только по дронам. Фейерверки — дальше, наводятся на цель, могут сбить баллистику.
 * Сигнал красного камня выключает раздатчик (чтобы не тратил боезапас).
 */
public final class AirDefense {
    public static final String AA_TAG = "bpla_aa";
    /** Снаряды ПВО (слабые ссылки — исчезнут сами вместе с сущностью). */
    private static final java.util.Set<Entity> AA_PROJECTILES = java.util.Collections.newSetFromMap(new java.util.WeakHashMap<>());

    public static boolean isAAProjectile(Entity e) {
        return e != null && AA_PROJECTILES.contains(e);
    }

    private AirDefense() {
    }

    /** pos → когда можно стрелять снова. */
    private static final Map<ResourceKey<Level>, Map<Long, Long>> COOLDOWN = new HashMap<>();
    /** pos → когда стрелял последний раз (для «Шахеды охотятся на ПВО»). */
    private static final Map<ResourceKey<Level>, Map<Long, Long>> LAST_FIRED = new HashMap<>();

    private static final class Guided {
        final FireworkRocketEntity rocket;
        final Entity target;
        final boolean sam;
        final boolean dark;
        int age;
        double lastDist = 999;
        Vec3 lastRocket, lastTarget;
        double minDist = 999;

        Guided(FireworkRocketEntity rocket, Entity target, boolean sam, boolean dark) {
            this.rocket = rocket;
            this.target = target;
            this.sam = sam;
            this.dark = dark;
        }
    }

    private static final List<Guided> GUIDED = new ArrayList<>();

    public static void reset() {
        COOLDOWN.clear();
        LAST_FIRED.clear();
        GUIDED.clear();
        THREATS.clear();                 // цели держат ссылку на закрытый мир
        LIGHT_CACHE.clear();             // время мира в новом мире меньше — старые записи никогда бы не устарели
    }

    // ================= Где стоят раздатчики (индекс) =================
    // Раньше каждые 5 тиков перебирались блок-сущности всех чанков вокруг каждой цели (до 23×23 = 529 чанков).
    // Теперь мод сам помнит, где стоят раздатчики: событие Fabric приходит, когда блок-сущность появляется
    // (поставили блок / загрузился чанк) и исчезает (сломали / чанк выгрузился).

    /** Измерение → позиции раздатчиков (BlockPos.asLong) в загруженных чанках. */
    private static final Map<ResourceKey<Level>, Set<Long>> DISPENSERS = new java.util.concurrent.ConcurrentHashMap<>();

    public static void registerIndex() {
        net.fabricmc.fabric.api.event.lifecycle.v1.ServerBlockEntityEvents.BLOCK_ENTITY_LOAD.register((be, level) -> {
            if (be instanceof DispenserBlockEntity)
                DISPENSERS.computeIfAbsent(level.dimension(), k -> java.util.concurrent.ConcurrentHashMap.newKeySet()).add(be.getBlockPos().asLong());
        });
        net.fabricmc.fabric.api.event.lifecycle.v1.ServerBlockEntityEvents.BLOCK_ENTITY_UNLOAD.register((be, level) -> {
            if (!(be instanceof DispenserBlockEntity)) return;
            Set<Long> set = DISPENSERS.get(level.dimension());
            if (set != null) set.remove(be.getBlockPos().asLong());
        });
    }

    public static void clearIndex() {
        DISPENSERS.clear();
    }

    // ================= Тик =================

    /** Цели в каждом измерении: обновляются раз в 5 тиков (как раньше), используются следующие 5 тиков. */
    private static final Map<ResourceKey<Level>, List<Entity>> THREATS = new HashMap<>();

    public static void tick(MinecraftServer server) {
        tickGuided();
        if (!BplaConfig.get().airDefenseEnabled) return;
        int phase = server.getTickCount() % 5;
        if (phase == 0) THREATS.clear();
        for (ServerLevel level : server.getAllLevels()) {
            Set<Long> disp = DISPENSERS.get(level.dimension());
            if (disp == null || disp.isEmpty()) continue;             // в измерении нет ни одного раздатчика — нечего делать
            List<Entity> threats;
            if (phase == 0) {
                threats = new ArrayList<>();
                threats.addAll(level.getEntities(ModEntities.DRONE, d -> d.isAlive() && !d.isJammed()));
                threats.addAll(level.getEntities(ModEntities.MISSILE, Entity::isAlive));
                THREATS.put(level.dimension(), threats);
            } else {
                threats = THREATS.get(level.dimension());
                if (threats == null) continue;
                // список собран 1–4 тика назад: убираем сбитых/заглушённых, координаты берутся живые
                threats.removeIf(t -> !t.isAlive() || t instanceof DroneEntity d && d.isJammed());
            }
            if (threats.isEmpty()) continue;
            tickLevel(level, disp, threats, phase);
        }
    }

    /**
     * Каждый раздатчик проверяется раз в 5 тиков, как и раньше, но раздатчики разнесены по 5 тикам
     * (по позиции), чтобы большая база не давала пик нагрузки в один тик.
     * Кто проверяется — так же, как раньше: раздатчик в чанке не дальше r чанков от какой-либо цели.
     */
    private static void tickLevel(ServerLevel level, Set<Long> disp, List<Entity> threats, int phase) {
        BplaConfig cfg = BplaConfig.get();
        int r = (int) Math.ceil(Math.max(Math.max(cfg.aaArrowRange, cfg.aaFireworkRange), cfg.samRange) / 16.0) + 1;
        int n = threats.size();
        int[] tcx = new int[n], tcz = new int[n];
        for (int i = 0; i < n; i++) {
            Entity t = threats.get(i);
            tcx[i] = Mth.floor(t.getX()) >> 4;
            tcz[i] = Mth.floor(t.getZ()) >> 4;
        }
        for (long key : disp.toArray(new Long[0])) {
            if (Math.floorMod(Long.hashCode(key), 5) != phase) continue;
            int x = BlockPos.getX(key), z = BlockPos.getZ(key);
            int cx = x >> 4, cz = z >> 4;
            boolean near = false;
            for (int i = 0; i < n && !near; i++)
                near = Math.abs(cx - tcx[i]) <= r && Math.abs(cz - tcz[i]) <= r;
            if (!near || !level.hasChunk(cx, cz)) continue;
            if (level.getBlockEntity(BlockPos.of(key)) instanceof DispenserBlockEntity d && d.getBlockState().is(Blocks.DISPENSER)) {
                tryFire(level, d, threats, cfg);
            }
        }
    }

    private static void tryFire(ServerLevel level, DispenserBlockEntity disp, List<Entity> threats, BplaConfig cfg) {
        BlockPos pos = disp.getBlockPos();
        long now = level.getGameTime();
        Map<Long, Long> cd = COOLDOWN.computeIfAbsent(level.dimension(), k -> new HashMap<>());
        if (cd.getOrDefault(pos.asLong(), 0L) > now) return;
        if (level.hasNeighborSignal(pos)) return;                       // выключен красным камнем
        int top = level.getHeight(Heightmap.Types.MOTION_BLOCKING, pos.getX(), pos.getZ());
        if (top > pos.getY() + 1) {                                      // не под открытым небом
            if (cfg.debug) BplaThreat.LOG.info("[AA] {} закрыт сверху (top={})", pos.toShortString(), top);
            return;
        }

        int arrowSlot = -1, fireworkSlot = -1;
        for (int i = 0; i < disp.getContainerSize(); i++) {
            ItemStack s = disp.getItem(i);
            if (s.isEmpty()) continue;
            if (fireworkSlot < 0 && s.is(Items.FIREWORK_ROCKET)) fireworkSlot = i;
            if (arrowSlot < 0 && (s.is(Items.ARROW) || s.is(Items.SPECTRAL_ARROW) || s.is(Items.TIPPED_ARROW))) arrowSlot = i;
        }
        if (arrowSlot < 0 && fireworkSlot < 0) return;

        // ЗРК: раздатчик на магнетите (или на «радаре» из модов) бьёт дальше и лучше сбивает баллистику
        boolean sam = isSamBase(level, pos.below());
        // ночью без прожектора ПВО почти слепое: меньше дальность, хуже точность
        boolean night = !level.isBrightOutside();
        BlockPos light = night ? findSearchlight(level, pos, cfg) : null;
        boolean dark = night && light == null && cfg.searchlightsMatter;
        double rangeK = dark ? cfg.darkRangeFactor : 1.0;
        double fwRange = (sam ? cfg.samRange : cfg.aaFireworkRange) * rangeK;
        double arrowRange = cfg.aaArrowRange * rangeK;

        Vec3 muzzle = Vec3.atCenterOf(pos).add(0, 1.0, 0);
        Entity best = null;
        double bestD = Double.MAX_VALUE;
        boolean useFirework = false;
        double arrowRange2 = arrowRange * arrowRange, fwRange2 = fwRange * fwRange;
        for (Entity t : threats) {
            // сначала квадрат расстояния (без корня): большинство целей обычно вне досягаемости
            double d2 = t.position().distanceToSqr(muzzle);
            boolean missile = t instanceof MissileEntity;
            boolean canArrow = !missile && arrowSlot >= 0 && d2 <= arrowRange2;
            boolean canFw = fireworkSlot >= 0 && d2 <= fwRange2;
            if (!canArrow && !canFw) continue;
            double d = Math.sqrt(d2);
            // баллистика важнее дронов
            double score = missile ? d - 1000 : d;
            if (score < bestD) {
                bestD = score;
                best = t;
                useFirework = missile || !canArrow;
            }
        }
        if (best == null) {
            if (cfg.debug) BplaThreat.LOG.info("[AA] {} arrows={} fw={} threats={} — цель вне досягаемости", pos.toShortString(), arrowSlot, fireworkSlot, threats.size());
            return;
        }
        if (cfg.debug) BplaThreat.LOG.info("[AA] {} стреляет {} по {} ({} м){}{}", pos.toShortString(), useFirework ? "ракетой" : "стрелой",
                best.getType().toShortString(), (int) best.position().distanceTo(muzzle), sam ? " [ЗРК]" : "",
                dark ? " [темно, нет прожектора]" : light != null ? " [прожектор]" : "");
        if (light != null) searchlightBeam(level, Vec3.atCenterOf(light).add(0, 0.6, 0), best);

        if (useFirework) {
            ItemStack shot = disp.removeItem(fireworkSlot, 1);
            fireRocket(level, muzzle, shot, best, cfg, sam, dark);
            cd.put(pos.asLong(), now + cfg.aaFireworkCooldownTicks);
            level.playSound(null, pos, ModSounds.AA_LAUNCH, SoundSource.BLOCKS, 3.0f, 0.9f + ThreadLocalRandom.current().nextFloat() * 0.2f);
        } else {
            disp.removeItem(arrowSlot, 1);
            fireArrow(level, muzzle, best, cfg, dark);
            cd.put(pos.asLong(), now + cfg.aaArrowCooldownTicks);
            level.playSound(null, pos, ModSounds.AA_SHOT, SoundSource.BLOCKS, 2.0f, 0.9f + ThreadLocalRandom.current().nextFloat() * 0.2f);
        }
        disp.setChanged();
        LAST_FIRED.computeIfAbsent(level.dimension(), k -> new HashMap<>()).put(pos.asLong(), now);
        for (ServerPlayer p : level.players()) {
            if (p.distanceToSqr(muzzle) < 48 * 48) Achievements.award(p, "air_defense");
        }
    }

    /** Упреждение: куда будет цель, когда долетит снаряд. */
    private static Vec3 lead(Vec3 from, Entity target, double speed) {
        Vec3 tp = target.position().add(0, target.getBbHeight() * 0.5, 0);
        Vec3 tv = target.getDeltaMovement();
        double t = from.distanceTo(tp) / speed;
        Vec3 pred = tp;
        for (int i = 0; i < 3; i++) {
            pred = tp.add(tv.scale(t));
            t = from.distanceTo(pred) / speed;
        }
        return pred;
    }

    private static void fireArrow(ServerLevel level, Vec3 muzzle, Entity target, BplaConfig cfg, boolean dark) {
        Vec3 aim = lead(muzzle, target, cfg.aaArrowSpeed);
        double t = muzzle.distanceTo(aim) / cfg.aaArrowSpeed;
        aim = aim.add(0, 0.5 * 0.05 * t * t, 0); // поправка на падение стрелы
        Vec3 dir = aim.subtract(muzzle);
        Arrow arrow = new Arrow(level, muzzle.x, muzzle.y, muzzle.z, new ItemStack(Items.ARROW), null);
        arrow.pickup = AbstractArrow.Pickup.ALLOWED;
        arrow.setBaseDamage(cfg.aaArrowDamage);
        AA_PROJECTILES.add(arrow);
        arrow.shoot(dir.x, dir.y, dir.z, (float) cfg.aaArrowSpeed, (float) (cfg.aaInaccuracy * (dark ? cfg.darkInaccuracyFactor : 1.0)));
        level.addFreshEntity(arrow);
    }

    private static void fireRocket(ServerLevel level, Vec3 muzzle, ItemStack stack, Entity target, BplaConfig cfg, boolean sam, boolean dark) {
        FireworkRocketEntity rocket = new FireworkRocketEntity(level, stack, muzzle.x, muzzle.y, muzzle.z, true);
        Vec3 dir = lead(muzzle, target, cfg.aaRocketSpeed).subtract(muzzle).normalize();
        double speed = sam ? cfg.samRocketSpeed : cfg.aaRocketSpeed;
        dir = lead(muzzle, target, speed).subtract(muzzle).normalize();
        rocket.setDeltaMovement(dir.scale(speed));
        AA_PROJECTILES.add(rocket);
        level.addFreshEntity(rocket);
        GUIDED.add(new Guided(rocket, target, sam, dark));
    }

    /** Наведение зенитных ракет каждый тик. */
    private static void tickGuided() {
        if (GUIDED.isEmpty()) return;
        BplaConfig cfg = BplaConfig.get();
        Iterator<Guided> it = GUIDED.iterator();
        while (it.hasNext()) {
            Guided g = it.next();
            g.age++;
            Entity t = g.target;
            if (!(g.rocket.level() instanceof ServerLevel level) || t.isRemoved() || !t.isAlive() || g.age > 100) {
                if (cfg.debug) BplaThreat.LOG.info("[AA] ракета сопровождения закончена: возраст {}, мин. сближение {} м, ракета {}",
                        g.age, String.format("%.1f", g.minDist), g.rocket.isRemoved() ? "взорвалась" : "летит");
                it.remove();
                continue;
            }
            Vec3 tp = t.position().add(0, t.getBbHeight() * 0.5, 0);
            // у ракеты-перехватчика неконтактный взрыватель: баллистика очень быстрая, прямого попадания почти не бывает
            double fuse = t instanceof MissileEntity ? 20.0 : (g.dark ? 1.2 : 2.5);
            boolean hit;
            if (g.rocket.isRemoved()) {
                hit = g.lastDist < 4.0; // ракета взорвалась сама рядом с целью
            } else {
                Vec3 rp = g.rocket.position();
                // ближайшее сближение за последний тик (на встречных курсах цели проскакивают мимо за один тик)
                double dist = rp.distanceTo(tp);
                if (g.lastRocket != null && g.lastTarget != null) {
                    Vec3 a = g.lastRocket.subtract(g.lastTarget), b = rp.subtract(tp), ab = b.subtract(a);
                    double len2 = ab.lengthSqr();
                    double k = len2 < 1e-6 ? 0 : Mth.clamp(-a.dot(ab) / len2, 0.0, 1.0);
                    dist = Math.min(dist, a.add(ab.scale(k)).length());
                }
                g.lastRocket = rp;
                g.lastTarget = tp;
                g.lastDist = dist;
                g.minDist = Math.min(g.minDist, dist);
                hit = dist < fuse;
                if (!hit) {
                    double speed = g.sam ? cfg.samRocketSpeed : cfg.aaRocketSpeed;
                    Vec3 aim = tp.add(t.getDeltaMovement().scale(Math.min(dist / speed, 10)));
                    g.rocket.setDeltaMovement(aim.subtract(g.rocket.position()).normalize().scale(speed));
                    continue;
                }
            }
            if (hit) {
                if (cfg.debug) BplaThreat.LOG.info("[AA] попадание по {} (сближение {} м)", t.getType().toShortString(), String.format("%.1f", g.minDist));
                Effects.interceptFlash(level, tp);
                if (!g.rocket.isRemoved()) g.rocket.discard();
                if (t instanceof DroneEntity drone) {
                    drone.shotDownByAirDefense(level);
                } else if (t instanceof MissileEntity missile
                        && ThreadLocalRandom.current().nextDouble() < (g.sam ? cfg.samInterceptChance : cfg.missileInterceptChance) * missile.interceptFactor()) {
                    missile.intercept(level);
                }
            }
            it.remove();
        }
    }

    // ================= ЗРК, прожекторы, ложные цели =================

    private static boolean isSamBase(ServerLevel level, BlockPos pos) {
        var st = level.getBlockState(pos);
        if (st.is(Blocks.LODESTONE)) return true;
        String id = net.minecraft.core.registries.BuiltInRegistries.BLOCK.getKey(st.getBlock()).getPath();
        return id.contains("radar");
    }

    /** Источник света, бьющий в небо: маяк, концевой стержень, лампа, морской фонарь, светокамень, прожекторы из модов. */
    private static boolean isSearchlight(net.minecraft.world.level.block.state.BlockState st) {
        if (st.is(Blocks.BEACON) || st.is(Blocks.SEA_LANTERN) || st.is(Blocks.GLOWSTONE) || st.is(Blocks.SHROOMLIGHT)
                || st.is(Blocks.PEARLESCENT_FROGLIGHT) || st.is(Blocks.VERDANT_FROGLIGHT) || st.is(Blocks.OCHRE_FROGLIGHT)) return true;
        if (st.is(Blocks.END_ROD)) return true;
        if (st.is(Blocks.REDSTONE_LAMP)) return st.getValue(net.minecraft.world.level.block.state.properties.BlockStateProperties.LIT);
        String id = net.minecraft.core.registries.BuiltInRegistries.BLOCK.getKey(st.getBlock()).getPath();
        return id.contains("searchlight") || id.contains("spotlight") || id.contains("floodlight");
    }

    private static final Map<Long, long[]> LIGHT_CACHE = new HashMap<>();

    /** Прожектор рядом с ПВО (до 8 блоков), светящий в открытое небо. */
    private static BlockPos findSearchlight(ServerLevel level, BlockPos aa, BplaConfig cfg) {
        long now = level.getGameTime();
        long[] c = LIGHT_CACHE.get(aa.asLong());
        if (c != null && now - c[0] < 100) return c[1] == Long.MIN_VALUE ? null : BlockPos.of(c[1]);
        BlockPos found = null;
        int rad = cfg.searchlightRadius;
        BlockPos.MutableBlockPos m = new BlockPos.MutableBlockPos();
        outer:
        for (int dy = -3; dy <= 6; dy++)
            for (int dx = -rad; dx <= rad; dx++)
                for (int dz = -rad; dz <= rad; dz++) {
                    m.set(aa.getX() + dx, aa.getY() + dy, aa.getZ() + dz);
                    if (!isSearchlight(level.getBlockState(m))) continue;
                    int top = level.getHeight(Heightmap.Types.MOTION_BLOCKING, m.getX(), m.getZ());
                    if (top <= m.getY() + 1) { found = m.immutable(); break outer; }
                }
        LIGHT_CACHE.put(aa.asLong(), new long[]{now, found == null ? Long.MIN_VALUE : found.asLong()});
        return found;
    }

    /** Луч прожектора, который «ловит» цель. */
    private static void searchlightBeam(ServerLevel level, Vec3 from, Entity target) {
        Vec3 to = target.position().add(0, target.getBbHeight() * 0.5, 0);
        Vec3 d = to.subtract(from);
        int n = (int) Math.min(40, d.length() / 1.5);
        for (int i = 1; i <= n; i++) {
            Vec3 p = from.add(d.scale(i / (double) n));
            level.sendParticles(net.minecraft.core.particles.ParticleTypes.END_ROD, p.x, p.y, p.z, 1, 0.05, 0.05, 0.05, 0.0);
        }
    }

    /** Ложная цель: стойка для брони, на которой надета хоть какая-то броня. */
    public static boolean isDecoy(Entity e) {
        if (!(e instanceof net.minecraft.world.entity.LivingEntity le) || e.getType() != net.minecraft.world.entity.EntityTypes.ARMOR_STAND) return false;
        for (net.minecraft.world.entity.EquipmentSlot s : new net.minecraft.world.entity.EquipmentSlot[]{
                net.minecraft.world.entity.EquipmentSlot.HEAD, net.minecraft.world.entity.EquipmentSlot.CHEST,
                net.minecraft.world.entity.EquipmentSlot.LEGS, net.minecraft.world.entity.EquipmentSlot.FEET}) {
            if (!le.getItemBySlot(s).isEmpty()) return true;
        }
        return false;
    }

    /** Ближайшая ложная цель возле игрока. */
    public static net.minecraft.world.entity.LivingEntity findDecoy(ServerLevel level, Vec3 near, BplaConfig cfg) {
        if (!cfg.decoysEnabled) return null;
        var box = new net.minecraft.world.phys.AABB(near, near).inflate(cfg.decoyRadius, 32, cfg.decoyRadius);
        net.minecraft.world.entity.LivingEntity best = null;
        double bd = Double.MAX_VALUE;
        for (net.minecraft.world.entity.LivingEntity e : level.getEntitiesOfClass(net.minecraft.world.entity.LivingEntity.class, box, AirDefense::isDecoy)) {
            int top = level.getHeight(Heightmap.Types.MOTION_BLOCKING, Mth.floor(e.getX()), Mth.floor(e.getZ()));
            if (top > Mth.floor(e.getEyeY())) continue; // стоит под крышей — сверху не видно
            double d = e.position().distanceToSqr(near);
            if (d < bd) { bd = d; best = e; }
        }
        return best;
    }

    // ================= Для дронов: где работает ПВО =================

    /** Ближайшее ПВО, которое недавно стреляло (дрон заметил его и может атаковать). */
    public static BlockPos findActiveAirDefense(ServerLevel level, Vec3 from, double range) {
        Map<Long, Long> fired = LAST_FIRED.get(level.dimension());
        if (fired == null || fired.isEmpty()) return null;
        long now = level.getGameTime();
        long mem = BplaConfig.get().aaActiveMemorySeconds * 20L;
        BlockPos best = null;
        double bestD = range * range;
        Iterator<Map.Entry<Long, Long>> it = fired.entrySet().iterator();
        while (it.hasNext()) {
            Map.Entry<Long, Long> e = it.next();
            if (now - e.getValue() > mem) {
                it.remove();
                continue;
            }
            BlockPos p = BlockPos.of(e.getKey());
            double d = Vec3.atCenterOf(p).distanceToSqr(from);
            if (d < bestD) {
                bestD = d;
                best = p;
            }
        }
        return best;
    }
}
