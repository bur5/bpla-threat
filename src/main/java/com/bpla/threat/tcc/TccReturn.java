package com.bpla.threat.tcc;

import com.bpla.threat.BplaThreat;
import com.bpla.threat.entity.TccEntity;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Holder;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.util.Mth;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.ai.attributes.AttributeModifier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.ai.gossip.GossipType;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.entity.npc.villager.Villager;
import net.minecraft.world.entity.npc.villager.VillagerProfession;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;

import java.util.List;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Этап 3: забранные жители возвращаются через 2–4 игровых дня — уже другими (без новых предметов):
 * «Ветеран» — больше здоровья, сам бьёт монстров и ТЦК рядом с деревней;
 * «Поранений» — меньше здоровья, медленнее ходит, торгует дешевле;
 * «Повернувся» — сменил профессию (ремесло из учебки).
 * Метка над головой — имя с пометкой. Тип хранится в тегах сущности (bpla_vet/bpla_wounded/bpla_changed).
 */
public final class TccReturn {
    private TccReturn() {
    }

    public static final String VET = "bpla_vet", WOUNDED = "bpla_wounded", CHANGED = "bpla_changed";

    static boolean bringBack(ServerLevel level, TccStore.Taken t) {
        BlockPos h = t.home();
        double a = level.getRandom().nextDouble() * Math.PI * 2;
        int x = Mth.floor(h.getX() + Math.cos(a) * 20), z = Mth.floor(h.getZ() + Math.sin(a) * 20);
        if (!level.isLoaded(new BlockPos(x, 0, z))) {
            x = h.getX();
            z = h.getZ();
        }
        int y = level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z);
        Entity e = TccRaids.spawnFromTag(level, t.tag(), new Vec3(x + 0.5, y, z + 0.5));
        if (e == null) return true;
        if (e instanceof Mob m) {
            change(level, m);
            m.getNavigation().moveTo(h.getX() + 0.5, h.getY(), h.getZ() + 0.5, 0.6);
        }
        for (ServerPlayer p : level.players()) {
            if (p.position().distanceToSqr(Vec3.atCenterOf(h)) < 96 * 96)
                p.sendSystemMessage(Component.translatable("bpla.tcc.returned", e.getDisplayName()).withStyle(ChatFormatting.GREEN));
        }
        BplaThreat.LOG.info("[TCC] villager returned near {}", h.toShortString());
        return true;
    }

    /** Чем вернулся: ветеран / раненый / новая профессия. */
    private static void change(ServerLevel level, Mob m) {
        ThreadLocalRandom r = ThreadLocalRandom.current();
        double k = r.nextDouble();
        String tag, label;
        if (k < 0.4) {
            tag = VET;
            label = "bpla.tcc.vet";
            addMod(m, Attributes.MAX_HEALTH, "vet_health", 10.0, AttributeModifier.Operation.ADD_VALUE);
            addMod(m, Attributes.ATTACK_DAMAGE, "vet_attack", 3.0, AttributeModifier.Operation.ADD_VALUE);
        } else if (k < 0.75) {
            tag = WOUNDED;
            label = "bpla.tcc.wounded";
            addMod(m, Attributes.MAX_HEALTH, "wounded_health", -6.0, AttributeModifier.Operation.ADD_VALUE);
            addMod(m, Attributes.MOVEMENT_SPEED, "wounded_speed", -0.3, AttributeModifier.Operation.ADD_MULTIPLIED_TOTAL);
        } else {
            tag = CHANGED;
            label = "bpla.tcc.changed";
            if (m instanceof Villager v) newProfession(level, v);
        }
        m.addTag(tag);
        m.setHealth(m.getMaxHealth());
        Component base = m.hasCustomName() ? m.getCustomName() : m.getType().getDescription();
        m.setCustomName(Component.translatable(label, base));
        m.setCustomNameVisible(true);
    }

    private static void addMod(Mob m, Holder<net.minecraft.world.entity.ai.attributes.Attribute> attr, String id, double v, AttributeModifier.Operation op) {
        var inst = m.getAttribute(attr);
        if (inst == null) return;
        var mid = BplaThreat.id(id);
        if (inst.getModifier(mid) == null) inst.addPermanentModifier(new AttributeModifier(mid, v, op));
    }

    private static void newProfession(ServerLevel level, Villager v) {
        var reg = level.registryAccess().lookupOrThrow(Registries.VILLAGER_PROFESSION);
        String[] ids = {"armorer", "weaponsmith", "toolsmith", "butcher", "leatherworker", "mason"};
        String id = ids[ThreadLocalRandom.current().nextInt(ids.length)];
        var key = net.minecraft.resources.ResourceKey.create(Registries.VILLAGER_PROFESSION, net.minecraft.resources.Identifier.withDefaultNamespace(id));
        reg.get(key).ifPresent(prof -> {
            v.setVillagerData(v.getVillagerData().withProfession(prof).withLevel(1));
            v.setVillagerXp(0);
            v.setOffers(null);
        });
    }

    /** Ветераны бьют монстров и ТЦК рядом (раз в полсекунды). */
    public static void tick(MinecraftServer server) {
        if (server.getTickCount() % 10 != 3) return;
        for (ServerLevel level : server.getAllLevels()) {
            for (ServerPlayer pl : level.players()) {
                for (Mob vet : level.getEntitiesOfClass(Mob.class, pl.getBoundingBox().inflate(48, 16, 48), e -> e.entityTags().contains(VET) && e.isAlive())) {
                    LivingEntity foe = null;
                    double bd = 7 * 7;
                    for (LivingEntity e : level.getEntitiesOfClass(LivingEntity.class, vet.getBoundingBox().inflate(7),
                            e -> e.isAlive() && (e instanceof Enemy) && !(e instanceof net.minecraft.world.entity.monster.Creeper))) {
                        double d = e.distanceToSqr(vet);
                        if (d < bd) {
                            bd = d;
                            foe = e;
                        }
                    }
                    if (foe == null) continue;
                    if (bd > 2.6 * 2.6) {
                        vet.getNavigation().moveTo(foe, 0.8);
                    } else if (ThreadLocalRandom.current().nextInt(2) == 0) {
                        Swing.main(vet);
                        vet.getLookControl().setLookAt(foe, 30f, 30f);
                        foe.hurtServer(level, level.damageSources().mobAttack(vet), 4.0f);
                    }
                }
            }
        }
    }

    /** Раненый торгует дешевле: перед торговлей «хорошие слухи» о покупателе. */
    public static InteractionResult onUseEntity(Player player, Level level, InteractionHand hand, Entity e) {
        if (level.isClientSide() || !(e instanceof Villager v) || !v.entityTags().contains(WOUNDED)) return InteractionResult.PASS;
        v.getGossips().add(player.getUUID(), GossipType.MINOR_POSITIVE, 40);
        return InteractionResult.PASS;
    }

    static List<String> tags() {
        return List.of(VET, WOUNDED, CHANGED);
    }

    static boolean unusedTcc(TccEntity t) {
        return t == null;
    }
}
