package com.bpla.threat;

import net.minecraft.network.chat.Component;

import java.lang.reflect.Field;
import java.util.List;
import java.util.Locale;

/**
 * Пресеты сложности: одной командой (/bpla difficulty) или кнопкой на экране настроек меняют частоту дронов и баллистики,
 * облавы ТЦК, их квоты и шанс концертов. Пресет один раз записывает значения в обычные поля конфига, поэтому любое из них
 * потом можно подправить отдельно. Выключатели (randomEnabled, tccEnabled, concertEnabled и другие) пресет не трогает.
 * «Нормально» — значения по умолчанию из {@link BplaConfig}.
 */
public enum Difficulty {
    EASY("easy"), NORMAL("normal"), HARD("hard");

    /** Поля, которые меняет пресет. */
    public static final List<String> FIELDS = List.of(
            "smallWaveDaysMin", "smallWaveDaysMax", "smallWaveDronesMin", "smallWaveDronesMax",
            "bigAttackDaysMin", "bigAttackDaysMax", "bigAttackAlertsMin", "bigAttackAlertsMax", "bigWaveDronesMin", "bigWaveDronesMax",
            "ballisticPerHour", "ballisticMissilesMin", "ballisticMissilesMax",
            "tccRaidChancePerDay", "tccVillageCooldownDays", "tccMembersMin", "tccMembersMax", "tccQuotaMin", "tccQuotaMax",
            "concertAfterVictoryChance", "concertMaidanDays", "concertRandomChancePerDay");

    public final String id;

    Difficulty(String id) {
        this.id = id;
    }

    private BplaConfig preset() {
        BplaConfig c = new BplaConfig();
        switch (this) {
            case EASY -> {
                c.smallWaveDaysMin = 4;
                c.smallWaveDaysMax = 8;
                c.smallWaveDronesMin = 1;
                c.smallWaveDronesMax = 2;
                c.bigAttackDaysMin = 20;
                c.bigAttackDaysMax = 35;
                c.bigAttackAlertsMin = 1;
                c.bigAttackAlertsMax = 2;
                c.bigWaveDronesMin = 3;
                c.bigWaveDronesMax = 6;
                c.ballisticPerHour = 0.05;
                c.ballisticMissilesMax = 2;
                c.tccRaidChancePerDay = 0.15;
                c.tccVillageCooldownDays = 6;
                c.tccMembersMin = 4;
                c.tccMembersMax = 5;
                c.tccQuotaMin = 1;
                c.tccQuotaMax = 2;
                c.concertAfterVictoryChance = 0.75;
                c.concertMaidanDays = 1;
                c.concertRandomChancePerDay = 0.10;
            }
            case HARD -> {
                c.smallWaveDaysMin = 1;
                c.smallWaveDaysMax = 2.5;
                c.smallWaveDronesMin = 3;
                c.smallWaveDronesMax = 5;
                c.bigAttackDaysMin = 5;
                c.bigAttackDaysMax = 10;
                c.bigAttackAlertsMin = 3;
                c.bigAttackAlertsMax = 5;
                c.bigWaveDronesMin = 9;
                c.bigWaveDronesMax = 15;
                c.ballisticPerHour = 0.40;
                c.ballisticMissilesMin = 2;
                c.ballisticMissilesMax = 7;
                c.tccRaidChancePerDay = 0.60;
                c.tccVillageCooldownDays = 2;
                c.tccMembersMin = 7;
                c.tccMembersMax = 10;
                c.tccQuotaMin = 4;
                c.tccQuotaMax = 6;
                c.concertAfterVictoryChance = 0.30;
                c.concertMaidanDays = 4;
                c.concertRandomChancePerDay = 0.02;
            }
            default -> {
            }
        }
        return c;
    }

    /** Записать значения пресета в настройки (остальные поля не меняются). */
    public void apply(BplaConfig to) {
        BplaConfig from = preset();
        try {
            for (String f : FIELDS) {
                Field field = BplaConfig.class.getField(f);
                field.set(to, field.get(from));
            }
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException(e);
        }
        to.difficulty = id;
    }

    /** Настройки в точности такие, как в этом пресете. */
    public boolean matches(BplaConfig c) {
        BplaConfig mine = preset();
        try {
            for (String f : FIELDS) {
                Field field = BplaConfig.class.getField(f);
                if (!field.get(mine).equals(field.get(c))) return false;
            }
            return true;
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException(e);
        }
    }

    /** Какой пресет сейчас действует; null — значения правили вручную. */
    public static Difficulty current(BplaConfig c) {
        for (Difficulty d : values()) if (d.matches(c)) return d;
        return null;
    }

    public Component title() {
        return title(this);
    }

    public static Component title(Difficulty d) {
        return Component.translatable("bpla.difficulty." + (d == null ? "custom" : d.id));
    }

    /** Что это значит в игре — по строке на тему. */
    public static List<Component> describe(BplaConfig c) {
        return List.of(
                Component.translatable("bpla.difficulty.info.small", range(c.smallWaveDaysMin, c.smallWaveDaysMax), range(c.smallWaveDronesMin, c.smallWaveDronesMax)),
                Component.translatable("bpla.difficulty.info.big", range(c.bigAttackDaysMin, c.bigAttackDaysMax), range(c.bigAttackAlertsMin, c.bigAttackAlertsMax)),
                Component.translatable("bpla.difficulty.info.ballistic", num(c.ballisticPerHour), range(c.ballisticMissilesMin, c.ballisticMissilesMax)),
                Component.translatable("bpla.difficulty.info.tcc", Math.round(c.tccRaidChancePerDay * 100), range(c.tccQuotaMin, c.tccQuotaMax)),
                Component.translatable("bpla.difficulty.info.concert", Math.round(c.concertAfterVictoryChance * 100)));
    }

    private static String num(double v) {
        return v == Math.rint(v) ? String.valueOf((long) v) : String.format(Locale.ROOT, "%.2f", v).replaceAll("0$", "");
    }

    private static String range(double a, double b) {
        return a >= b ? num(a) : num(a) + "–" + num(b);
    }
}
