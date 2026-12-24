package com.bpla.threat.shelter;

import com.bpla.threat.maidan.MaidanData;
import com.google.gson.Gson;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;

import java.io.IOException;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;

/**
 * Чертёж укрытия (tools/gen_shelters.py → resources/bpla_threat/shelters/*.json).
 * Локальные координаты: x — вправо, y — вверх, z — вглубь; вход смотрит на −z. ground — уровень, на котором стоят у входа.
 */
public final class ShelterBlueprint {
    /** Что означает клетка чертежа. */
    public static final byte KEEP = 0, SAFE = 1, STAIR = 2, CLEAR = 3, TOP = 4, SOIL = 5, PATH = 6, BLOCK = 7;

    static final class SignText {
        int[] pos;
        String[] lines;
        String color;
        boolean glow;
    }

    static final class Chest {
        int[] pos;
        String loot;
    }

    /** Крупная надпись краской на стене (текстовый дисплей). */
    static final class Paint {
        double[] pos;
        String text;
        float scale;
    }

    static final class Data {
        int[] pos;
        String snbt;
    }

    private static final class Raw {
        String name;
        int w, h, d, ground;
        String[] palette;
        int[] runs;
        int[] approach, landing;
        SignText[] signs;
        Chest[] chests;
        Data[] data;
        Paint[] paints;
        int[][] vents, slots, stage;
        int[] stageDir, stageSlots;
    }

    public final ShelterKind kind;
    public final int w, h, d, ground;
    public final int[] approach, landing;
    /** Места для людей: x, y, z и точка, куда смотреть. */
    public final int[][] slots;
    /** Концерт в укрытии: места артистов (первое — дива), куда они смотрят (dx, dz) и какие места публики при этом заняты. */
    public final int[][] stage;
    public final int[] stageDir;
    final int[] stageSlots;
    final int[][] vents;
    final SignText[] signs;
    final Chest[] chests;
    final Data[] data;
    final Paint[] paints;
    private final String[] palette;
    private final byte[] code;
    private final short[] cells;
    /** Самая нижняя занятая клетка колонки (−1 — колонка пустая). */
    final int[] low;
    /** Колонка выходит на поверхность: 0 — нет, 1 — постройка или насыпь, 2 — только место перед входом. */
    final byte[] surface;
    /** Сколько всего блоков в постройке. */
    public final int blocks;
    private final Map<String, BlockState[]> byWood = new HashMap<>();

    private ShelterBlueprint(ShelterKind kind, Raw r) {
        this.kind = kind;
        w = r.w;
        h = r.h;
        d = r.d;
        ground = r.ground;
        approach = r.approach;
        landing = r.landing;
        slots = r.slots;
        stage = r.stage;
        stageDir = r.stageDir;
        stageSlots = r.stageSlots;
        vents = r.vents;
        signs = r.signs;
        chests = r.chests;
        data = r.data;
        paints = r.paints;
        palette = r.palette;
        byte[] pc = new byte[palette.length];
        for (int i = 0; i < pc.length; i++) {
            pc[i] = switch (palette[i]) {
                case "#keep" -> KEEP;
                case "#safe" -> SAFE;
                case "#stair" -> STAIR;
                case "#clear" -> CLEAR;
                case "#top" -> TOP;
                case "#soil" -> SOIL;
                case "#path" -> PATH;
                default -> BLOCK;
            };
        }
        cells = new short[w * h * d];
        code = new byte[w * h * d];
        int at = 0;
        for (int i = 0; i < r.runs.length; i += 2)
            for (int k = 0; k < r.runs[i]; k++) {
                cells[at] = (short) r.runs[i + 1];
                code[at++] = pc[r.runs[i + 1]];
            }
        if (at != cells.length) throw new IllegalStateException("чертёж " + r.name + ": " + at + " клеток вместо " + cells.length);
        low = new int[w * d];
        surface = new byte[w * d];
        int n = 0;
        for (int x = 0; x < w; x++)
            for (int z = 0; z < d; z++) {
                int lo = -1;
                boolean built = false, clear = false;
                for (int y = 0; y < h; y++) {
                    byte c = code(x, y, z);
                    if (c == KEEP) continue;
                    if (lo < 0) lo = y;
                    if (c == BLOCK) n++;
                    if (y < ground - 1) continue;
                    if (c == CLEAR || c == PATH) clear = true;
                    else built = true;
                }
                low[x * d + z] = lo;
                surface[x * d + z] = (byte) (built ? 1 : clear ? 2 : 0);
            }
        blocks = n;
    }

    public byte code(int x, int y, int z) {
        if (x < 0 || y < 0 || z < 0 || x >= w || y >= h || z >= d) return KEEP;
        return code[(y * d + z) * w + x];
    }

    /** Состояния палитры для породы дерева деревни. Для особых клеток — null. */
    BlockState[] states(String wood) {
        return byWood.computeIfAbsent(wood, k -> {
            BlockState[] out = new BlockState[palette.length];
            for (int i = 0; i < out.length; i++)
                if (palette[i].charAt(0) != '#') out[i] = MaidanData.parseState(palette[i].replace("@wood", "minecraft:" + k));
            return out;
        });
    }

    BlockState state(BlockState[] states, int x, int y, int z) {
        BlockState s = states[cells[(y * d + z) * w + x]];
        return s == null ? Blocks.AIR.defaultBlockState() : s;
    }

    private static final Map<ShelterKind, ShelterBlueprint> CACHE = new HashMap<>();

    public static synchronized ShelterBlueprint of(ShelterKind kind) {
        return CACHE.computeIfAbsent(kind, k -> {
            String path = "/bpla_threat/shelters/" + k.file + ".json";
            try (var in = ShelterBlueprint.class.getResourceAsStream(path)) {
                if (in == null) throw new IOException(path + " not found");
                try (Reader r = new InputStreamReader(in, StandardCharsets.UTF_8)) {
                    return new ShelterBlueprint(k, new Gson().fromJson(r, Raw.class));
                }
            } catch (IOException e) {
                throw new RuntimeException("Не удалось загрузить чертёж укрытия " + path, e);
            }
        });
    }
}
