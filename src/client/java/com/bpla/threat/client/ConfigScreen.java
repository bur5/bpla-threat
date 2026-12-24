package com.bpla.threat.client;

import com.bpla.threat.BplaConfig;
import com.bpla.threat.Difficulty;
import com.bpla.threat.ThreatManager;
import net.minecraft.ChatFormatting;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.ContainerObjectSelectionList;
import net.minecraft.client.gui.components.CycleButton;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.components.Tooltip;
import net.minecraft.client.gui.components.events.GuiEventListener;
import net.minecraft.client.gui.narration.NarratableEntry;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.CommonComponents;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.MutableComponent;

import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

/**
 * Экран настроек мода (кнопка в Mod Menu): пресет сложности одной кнопкой и все поля конфига по разделам, с поиском.
 * Правит копию настроек; «Сохранить» записывает её в config/bpla_threat.json и сразу применяет в одиночной игре.
 * На чужом сервере настройки лежат у него, поэтому там доступна только смена сложности (командой, нужны права OP).
 * Подписи — tools/config_lang.py; скрипт же проверяет в CI, что у каждого поля есть подпись и раздел.
 */
public class ConfigScreen extends Screen {
    private static final Map<String, List<String>> GROUPS = new LinkedHashMap<>();

    static {
        GROUPS.put("schedule", List.of("randomEnabled", "smallWaveDaysMin", "smallWaveDaysMax", "smallWaveDronesMin", "smallWaveDronesMax",
                "bigAttackDaysMin", "bigAttackDaysMax", "bigAttackAlertsMin", "bigAttackAlertsMax", "bigWaveDronesMin", "bigWaveDronesMax",
                "bigAlertGapSecondsMin", "bigAlertGapSecondsMax", "nightPreference", "falseAlarmChance", "warningSeconds", "alertMinSeconds",
                "alertMaxSeconds", "randomCooldownSeconds", "minPlayersOnline", "monitorIntervalSeconds"));
        GROUPS.put("drones", List.of("flightMode", "cruiseHeight", "cruiseSpeed", "diveSpeed", "detectRange", "diveDistance", "igniteDistance",
                "explosionPower", "raidSpawnDistanceMin", "raidSpawnDistanceMax", "attackSheltered", "shelterMaxDepth", "lightningRodRadius",
                "jammedDronesExplode", "debrisFire", "engineSoundRange", "songEnabled", "songChancePerDrone", "songRange", "skyBoomRange"));
        GROUPS.put("targets", List.of("targetWeightPlayer", "targetWeightBuildings", "targetWeightMobs", "targetWeightAA", "aaActiveMemorySeconds",
                "buildingSearchRadius", "modBlocksCountAsBuildings", "structuresCountAsBuildings", "extraBuildingBlocks", "vehicleKeywords",
                "vanillaBoatsAreTargets", "decoysEnabled", "decoyRadius", "decoyChance", "netsEnabled"));
        GROUPS.put("defense", List.of("airDefenseEnabled", "aaArrowRange", "aaArrowDamage", "aaArrowSpeed", "aaInaccuracy", "aaArrowCooldownTicks",
                "aaFireworkRange", "aaFireworkCooldownTicks", "aaRocketSpeed", "samRange", "samInterceptChance", "samRocketSpeed",
                "searchlightsMatter", "searchlightRadius", "darkRangeFactor", "darkInaccuracyFactor"));
        GROUPS.put("ballistic", List.of("ballisticRandom", "ballisticPerHour", "ballisticMissilesMin", "ballisticMissilesMax", "ballisticTypeWeights",
                "ballisticWarningSeconds", "ballisticPower", "ballisticBuildingRadius", "missileSpeed", "missileAltitude", "missileInterceptChance",
                "missileSoundRange"));
        GROUPS.put("restore", List.of("restoreEnabled", "restoreDelaySeconds", "restoreBlocksPerTick", "restoreMobs"));
        GROUPS.put("tcc", List.of("tccEnabled", "tccRaidChancePerDay", "tccVillageCooldownDays", "tccMinVillagers", "tccMembersMin", "tccMembersMax",
                "tccQuotaMin", "tccQuotaMax", "tccRaidSeconds", "tccResistChance", "tccPlayerCaptureChance", "tccEscapeHits", "tccEscapeDistance",
                "tccBusSpeed", "tccReturnDaysMin", "tccReturnDaysMax", "tccSettlementEntities", "campDays", "campRecaptureDays", "campJailSeconds",
                "wantedDays"));
        GROUPS.put("concert", List.of("concertEnabled", "concertAfterVictoryChance", "concertMaidanDays", "concertRandomChancePerDay", "concertSongsMin",
                "concertSongsMax", "concertEncore", "concertEncoreAudience", "concertVillagersCome", "concertShelterEnabled"));
        GROUPS.put("shelter", List.of("villagersHide", "villagersRunToShelters", "villageSheltersEnabled", "villageShelterChance",
                "villageShelterBigChance", "villageCellarsMax", "shelterKeywords", "shelterRadius", "shelterSearchRadius"));
        GROUPS.put("maidan", List.of("maidanSnow", "anthemIntervalMinutes", "anthemHearRange", "chantIntervalSeconds"));
        GROUPS.put("other", List.of("discChanceDrone", "discChanceMissile", "discChanceTcc", "discChanceTccCommander", "debug"));
    }

    private static final int WHITE = 0xFFFFFFFF, GRAY = 0xFFA0A0A0, RED = 0xFFFF6060;
    private static final BplaConfig DEFAULTS = new BplaConfig();

    private final Screen parent;
    private final BplaConfig draft = BplaConfig.get().copy();
    /** Поля, где сейчас набрано что-то не то: пока они есть, сохранить нельзя. */
    private final Set<String> bad = new HashSet<>();
    private final Map<Difficulty, Button> presets = new LinkedHashMap<>();
    private String group = "schedule", query = "";
    private Rows rows;
    private Button save;

    public ConfigScreen(Screen parent) {
        super(Component.translatable("bpla.config.title"));
        this.parent = parent;
    }

    /** Подключены к чужому серверу: его конфиг отсюда не виден. */
    private boolean remote() {
        return minecraft.level != null && minecraft.getSingleplayerServer() == null;
    }

    @Override
    protected void init() {
        int w = Math.min(width - 16, 440), x = (width - w) / 2;
        presets.clear();
        int label = Math.max(70, font.width(Component.translatable("bpla.difficulty")) + 10), bw = (w - label - 8) / 3, i = 0;
        for (Difficulty d : Difficulty.values()) {
            Button b = Button.builder(d.title(), btn -> choose(d)).bounds(x + label + i++ * (bw + 4), 20, bw, 20).tooltip(presetTip(d)).build();
            presets.put(d, addRenderableWidget(b));
        }
        if (remote()) {
            addRenderableWidget(Button.builder(CommonComponents.GUI_DONE, b -> onClose()).bounds(width / 2 - 75, height - 26, 150, 20).build());
            return;
        }
        addRenderableWidget(CycleButton.<String>builder(g -> Component.translatable("bpla.config.group." + g), group).withValues(GROUPS.keySet())
                .create(x, 44, w / 2 - 2, 20, Component.translatable("bpla.config.group"), (b, g) -> {
                    group = g;
                    refill();
                }));
        EditBox search = new EditBox(font, x + w / 2 + 3, 45, w / 2 - 4, 18, Component.translatable("bpla.config.search"));
        search.setHint(Component.translatable("bpla.config.search").withStyle(ChatFormatting.DARK_GRAY));
        search.setValue(query);
        search.setResponder(q -> {
            query = q;
            refill();
        });
        addRenderableWidget(search);
        rows = addRenderableWidget(new Rows(width, height - 68 - 32, 68));
        save = addRenderableWidget(Button.builder(Component.translatable("bpla.config.save"), b -> save()).bounds(width / 2 - 154, height - 26, 150, 20)
                .tooltip(Tooltip.create(Component.translatable("bpla.config.world"))).build());
        addRenderableWidget(Button.builder(CommonComponents.GUI_CANCEL, b -> onClose()).bounds(width / 2 + 4, height - 26, 150, 20).build());
        refill();
    }

    private static Tooltip presetTip(Difficulty d) {
        BplaConfig c = new BplaConfig();
        d.apply(c);
        MutableComponent t = Component.empty();
        for (Component line : Difficulty.describe(c)) t.append(t.getSiblings().isEmpty() ? "• " : "\n• ").append(line);
        return Tooltip.create(t);
    }

    private void choose(Difficulty d) {
        if (remote()) {
            if (minecraft.player != null) minecraft.player.connection.sendCommand("bpla difficulty " + d.id);
            onClose();
            return;
        }
        d.apply(draft);
        refill();
    }

    /** Показать поля раздела (или всё, что нашлось по запросу). */
    private void refill() {
        bad.clear();
        List<Row> list = new ArrayList<>();
        String q = query.trim().toLowerCase(Locale.ROOT);
        for (Map.Entry<String, List<String>> g : GROUPS.entrySet()) {
            if (q.isEmpty() && !g.getKey().equals(group)) continue;
            for (String f : g.getValue())
                if (q.isEmpty() || name(f).getString().toLowerCase(Locale.ROOT).contains(q) || f.toLowerCase(Locale.ROOT).contains(q)) list.add(new Row(f));
        }
        rows.show(list);
        update();
    }

    /** Отметить действующий пресет и проверить, можно ли сохранять. */
    private void update() {
        Difficulty now = Difficulty.current(draft);
        presets.forEach((d, b) -> b.setMessage(d == now ? Component.literal("✔ ").append(d.title()).withStyle(ChatFormatting.GREEN) : d.title()));
        if (save != null) save.active = bad.isEmpty();
    }

    private void save() {
        if (!bad.isEmpty()) return;
        BplaConfig was = BplaConfig.get();
        Difficulty now = Difficulty.current(draft);
        if (now != null) draft.difficulty = now.id;
        BplaConfig.replace(draft);
        var server = minecraft.getSingleplayerServer();
        if (server != null) server.execute(() -> ThreatManager.onConfigChanged(server, was, draft));
        onClose();
    }

    @Override
    public void onClose() {
        minecraft.gui.setScreen(parent);
    }

    @Override
    public void extractRenderState(GuiGraphicsExtractor g, int mouseX, int mouseY, float delta) {
        super.extractRenderState(g, mouseX, mouseY, delta);
        int w = Math.min(width - 16, 440), x = (width - w) / 2;
        g.centeredText(font, title, width / 2, 7, WHITE);
        g.text(font, Component.translatable("bpla.difficulty"), x, 26, WHITE);
        if (remote()) g.textWithWordWrap(font, Component.translatable("bpla.config.remote"), x, 56, w, GRAY);
        else if (rows.children().isEmpty()) g.centeredText(font, Component.translatable("bpla.config.nothing"), width / 2, 90, GRAY);
    }

    // ---------------------------------------------------------------- значения

    private static Component name(String field) {
        return Component.translatable("bpla.config.field." + field);
    }

    private static Field field(String name) {
        try {
            return BplaConfig.class.getField(name);
        } catch (NoSuchFieldException e) {
            throw new IllegalStateException(e);
        }
    }

    private static Object read(BplaConfig c, String f) {
        try {
            return field(f).get(c);
        } catch (IllegalAccessException e) {
            throw new IllegalStateException(e);
        }
    }

    private void write(String f, Object v) {
        try {
            field(f).set(draft, v);
        } catch (IllegalAccessException e) {
            throw new IllegalStateException(e);
        }
    }

    /** Значение так, как его удобно править: целые без «.0», списки через запятую. */
    private static String text(Object v) {
        if (v instanceof Double d) return d == Math.rint(d) && Math.abs(d) < 1e9 ? String.valueOf(d.longValue()) : String.valueOf(d);
        if (v instanceof Collection<?> c) return String.join(", ", c.stream().map(String::valueOf).toList());
        return String.valueOf(v);
    }

    /** Вероятности и доли — от 0 до 1, остальные числа — просто не отрицательные. */
    private static double max(String f) {
        return f.contains("Chance") || f.equals("nightPreference") || f.equals("targetWeightAA") ? 1 : 1_000_000;
    }

    /** Разобрать набранный текст и записать в черновик. Возвращает, что не так (null — принято). */
    private Component accept(String f, String s) {
        Class<?> type = field(f).getType();
        s = s.trim();
        if (type == int.class || type == double.class) {
            double v;
            try {
                v = Double.parseDouble(s.replace(',', '.'));
            } catch (NumberFormatException e) {
                return Component.translatable("bpla.config.bad.number");
            }
            if (!(v >= 0 && v <= max(f))) return Component.translatable("bpla.config.bad.range", "0", text(max(f)));
            if (type == int.class && v != Math.rint(v)) return Component.translatable("bpla.config.bad.integer");
            write(f, type == int.class ? (Object) (int) v : (Object) v);
            return null;
        }
        List<String> parts = new ArrayList<>();
        for (String p : s.split(",")) if (!p.isBlank()) parts.add(p.trim());
        if (!f.equals("ballisticTypeWeights")) {
            write(f, parts);
            return null;
        }
        List<Integer> weights = new ArrayList<>();                                // три веса: «Искандер», «Кинжал», «Орешник»
        for (String p : parts) {
            if (!p.matches("\\d{1,6}")) return Component.translatable("bpla.config.bad.integer");
            weights.add(Integer.parseInt(p));
        }
        if (weights.size() != 3) return Component.translatable("bpla.config.default", text(read(DEFAULTS, f)));
        write(f, weights);
        return null;
    }

    // ---------------------------------------------------------------- список

    private final class Rows extends ContainerObjectSelectionList<Row> {
        Rows(int width, int height, int y) {
            super(ConfigScreen.this.minecraft, width, height, y, 24);
        }

        void show(List<Row> list) {
            replaceEntries(list);
            setScrollAmount(0);
        }

        @Override
        public int getRowWidth() {
            return Math.min(ConfigScreen.this.width - 28, 428);
        }

        @Override
        protected int scrollBarX() {
            return getRowRight() + 6;
        }
    }

    private final class Row extends ContainerObjectSelectionList.Entry<Row> {
        private final String field;
        private final Component label;
        private final AbstractWidget control;
        private final Button reset;

        Row(String field) {
            this.field = field;
            this.label = name(field);
            this.control = control();
            this.reset = Button.builder(Component.literal("←"), b -> {
                write(this.field, read(DEFAULTS.copy(), this.field));
                int at = rows.children().indexOf(this);
                double scroll = rows.scrollAmount();
                List<Row> list = new ArrayList<>(rows.children());
                bad.remove(this.field);
                if (at >= 0) list.set(at, new Row(this.field));
                rows.replaceEntries(list);
                rows.setScrollAmount(scroll);
                update();
            }).bounds(0, 0, 20, 20).tooltip(Tooltip.create(Component.translatable("bpla.config.reset"))).build();
        }

        private AbstractWidget control() {
            Object v = read(draft, field);
            if (v instanceof Boolean on)
                return CycleButton.onOffBuilder(on).displayOnlyValue().create(0, 0, 104, 20, label, (b, x) -> write(field, x));
            if (field.equals("flightMode"))
                return CycleButton.<String>builder(m -> Component.translatable("bpla.config.mode." + m), "FPV".equalsIgnoreCase(String.valueOf(v)) ? "FPV" : "SHAHED")
                        .withValues(List.of("SHAHED", "FPV")).displayOnlyValue().create(0, 0, 130, 20, label, (b, x) -> write(field, x));
            EditBox box = new EditBox(font, 0, 0, v instanceof Collection<?> ? 170 : 104, 20, label);
            box.setMaxLength(2000);
            box.setValue(text(v));
            box.moveCursorToStart(false);
            if (v instanceof Collection<?>) box.setHint(Component.translatable("bpla.config.empty").withStyle(ChatFormatting.DARK_GRAY));
            box.setResponder(s -> {
                Component why = accept(field, s);
                box.setTextColor(why == null ? EditBox.DEFAULT_TEXT_COLOR : RED);
                box.setTooltip(why == null ? null : Tooltip.create(why.copy().withStyle(ChatFormatting.RED)));
                if (why == null) bad.remove(field);
                else bad.add(field);
                update();
            });
            return box;
        }

        @Override
        public void extractContent(GuiGraphicsExtractor g, int mouseX, int mouseY, boolean hovered, float delta) {
            int y = getContentYMiddle() - 10;
            reset.setPosition(getContentRight() - 20, y);
            control.setPosition(getContentRight() - 24 - control.getWidth(), y);
            reset.active = bad.contains(field) || !Objects.equals(read(draft, field), read(DEFAULTS, field));
            int room = control.getX() - getContentX() - 6;
            String s = label.getString();
            if (font.width(s) > room) s = font.plainSubstrByWidth(s, room - font.width("…")).stripTrailing() + "…";
            g.text(font, s, getContentX(), getContentYMiddle() - 4, bad.contains(field) ? RED : WHITE);
            control.extractRenderState(g, mouseX, mouseY, delta);
            reset.extractRenderState(g, mouseX, mouseY, delta);
            if (hovered && mouseX < control.getX() - 4) {
                String def = read(DEFAULTS, field) instanceof Boolean b ? (b ? CommonComponents.OPTION_ON : CommonComponents.OPTION_OFF).getString() : text(read(DEFAULTS, field));
                if (def.length() > 60) def = def.substring(0, 60) + "…";
                if (def.isEmpty()) def = Component.translatable("bpla.config.empty").getString();
                g.setComponentTooltipForNextFrame(font, List.of(label, Component.translatable("bpla.config.default", def).withStyle(ChatFormatting.GRAY),
                        Component.literal(field).withStyle(ChatFormatting.DARK_GRAY)), mouseX, mouseY);
            }
        }

        @Override
        public List<? extends GuiEventListener> children() {
            return List.of(control, reset);
        }

        @Override
        public List<? extends NarratableEntry> narratables() {
            return List.of(control, reset);
        }
    }
}
