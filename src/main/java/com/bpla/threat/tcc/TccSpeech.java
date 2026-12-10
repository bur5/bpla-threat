package com.bpla.threat.tcc;

import com.bpla.threat.entity.TccEntity;
import net.minecraft.ChatFormatting;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;

import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Реплики работников ТЦК и людей учебки (всегда по-украински): фраза на 3 секунды появляется над головой
 * (вместо имени), тому, к кому обращаются, — ещё и строкой в чате. Ключи — bpla.say.&lt;набор&gt;.&lt;n&gt;.
 */
public final class TccSpeech {
    private TccSpeech() {
    }

    /** Сколько вариантов в каждом наборе фраз. */
    private static final Map<String, Integer> SETS = Map.ofEntries(
            Map.entry("arrive", 3), Map.entry("docs", 4), Map.entry("pass", 3), Map.entry("detain", 3),
            Map.entry("stop", 4), Map.entry("assault", 3), Map.entry("grab", 4), Map.entry("resist", 3),
            Map.entry("knock", 2), Map.entry("leave", 3), Map.entry("wanted", 2), Map.entry("patrol", 3),
            Map.entry("caught", 2), Map.entry("warn", 4), Map.entry("warn_night", 3), Map.entry("chase", 3),
            Map.entry("jail", 3), Map.entry("comply", 2), Map.entry("rumor", 8), Map.entry("cook", 3),
            Map.entry("doctor", 3), Map.entry("officer", 3), Map.entry("driver", 2), Map.entry("duty", 3),
            Map.entry("guard", 3), Map.entry("tower", 2));

    public static Component line(String set) {
        int n = SETS.getOrDefault(set, 1);
        return Component.translatable("bpla.say." + set + "." + (1 + ThreadLocalRandom.current().nextInt(n)));
    }

    public static void say(TccEntity t, String set) {
        say(t, set, null, line(set));
    }

    public static void say(TccEntity t, String set, ServerPlayer to) {
        say(t, set, to, line(set));
    }

    /** Сказать готовую фразу (например, слух с подставленным местом). force — без паузы между репликами. */
    public static void say(TccEntity t, String set, ServerPlayer to, Component phrase) {
        if (!(t.level() instanceof ServerLevel level) || !t.isAlive()) return;
        long now = level.getGameTime();
        boolean urgent = "stop".equals(set) || "detain".equals(set) || "chase".equals(set) || "caught".equals(set) || "jail".equals(set);
        if (now < t.sayCooldown && !urgent) return;
        t.sayCooldown = now + 50;
        t.sayUntil = now + 70;
        t.setCustomName(phrase.copy().withStyle(ChatFormatting.WHITE));
        t.setCustomNameVisible(true);
        if (to != null)
            to.sendSystemMessage(Component.translatable("bpla.say.fmt", t.roleName(), phrase).withStyle(ChatFormatting.GRAY));
    }
}
