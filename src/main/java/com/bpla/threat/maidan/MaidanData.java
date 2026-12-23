package com.bpla.threat.maidan;

import com.bpla.threat.BplaThreat;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.Property;

import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

/** Сцена Майдана из maidan.bin (генерируется скриптом tools/maidan_gen.py). */
public final class MaidanData {
    public static final int KEEP = 0, AIR = 1, FILL_DIRT = 2, FILL_STONE = 3;

    public final int w, h, d, ground;
    public final BlockState[] palette;
    /** [x][z][y] → индекс палитры. */
    public final short[] grid;
    public final List<Chest> chests = new ArrayList<>();
    public final List<Sign> signs = new ArrayList<>();
    public final List<Spawn> spawns = new ArrayList<>();
    public final List<int[]> fires = new ArrayList<>();
    public final int[] rally;
    /** Переходный пояс к окружающему рельефу: ширина и карта [x*d+z] (0 — ядро, 1..beltWidth — расстояние до ядра). */
    public int beltWidth;
    public byte[] belt;

    public record Chest(int x, int y, int z, String loot) {
    }

    public record Sign(int x, int y, int z, String[] lines) {
    }

    public record Spawn(int x, int y, int z, int role, int fire) {
    }

    /** Данные блока (SNBT): костры с едой, печи с продуктами. */
    public record BlockData(int x, int y, int z, String snbt) {
    }

    /** Картина (kind 1), рамка (2), светящаяся рамка (3). facing — 3D-индекс Direction. */
    public record Deco(int kind, int x, int y, int z, int facing, String id, int rot) {
    }

    /** Ванильное дерево: 0 дуб, 1 ель, 2 берёза, 3 раскидистый дуб. */
    public record Tree(int x, int y, int z, int kind) {
    }

    public final List<BlockData> blockData = new ArrayList<>();
    public final List<Deco> decos = new ArrayList<>();
    public final List<Tree> trees = new ArrayList<>();
    /** Колонки шаблона рядом с деревьями: тут не стираем листву/брёвна воздухом шаблона. */
    public java.util.BitSet treeZone;

    private static MaidanData INSTANCE;
    private static final java.util.Map<String, MaidanData> OTHERS = new java.util.HashMap<>();

    /** Другой шаблон того же формата (учебный центр ТЦК). */
    public static synchronized MaidanData load(String resource) {
        return OTHERS.computeIfAbsent(resource, r -> {
            try (InputStream in = MaidanData.class.getResourceAsStream(r)) {
                if (in == null) throw new IOException(r + " not found");
                return new MaidanData(new DataInputStream(new java.io.BufferedInputStream(in)));
            } catch (IOException e) {
                throw new RuntimeException("Не удалось загрузить " + r, e);
            }
        });
    }

    public static synchronized MaidanData get() {
        if (INSTANCE == null) {
            try (InputStream in = MaidanData.class.getResourceAsStream("/bpla_threat/maidan.bin")) {
                if (in == null) throw new IOException("maidan.bin not found");
                INSTANCE = new MaidanData(new DataInputStream(new java.io.BufferedInputStream(in)));
            } catch (IOException e) {
                throw new RuntimeException("Не удалось загрузить Майдан", e);
            }
        }
        return INSTANCE;
    }

    /** Расстояние колонки шаблона до ядра (0 — ядро). */
    public int beltAt(int x, int z) {
        return belt[x * d + z] & 0xff;
    }

    public int at(int x, int y, int z) {
        return grid[(x * d + z) * h + y];
    }

    private static int varint(DataInputStream in) throws IOException {
        int v = 0, shift = 0, b;
        do {
            b = in.readUnsignedByte();
            v |= (b & 0x7f) << shift;
            shift += 7;
        } while ((b & 0x80) != 0);
        return v;
    }

    private MaidanData(DataInputStream in) throws IOException {
        byte[] magic = new byte[4];
        in.readFully(magic);
        w = in.readUnsignedShort();
        h = in.readUnsignedShort();
        d = in.readUnsignedShort();
        ground = in.readUnsignedShort();
        int n = in.readUnsignedShort();
        palette = new BlockState[n];
        for (int i = 0; i < n; i++) {
            String s = in.readUTF();
            palette[i] = s.startsWith("#") ? null : parseState(s);
        }
        grid = new short[w * d * h];
        for (int x = 0; x < w; x++) {
            for (int z = 0; z < d; z++) {
                int runs = varint(in);
                int y = 0, base = (x * d + z) * h;
                for (int r = 0; r < runs; r++) {
                    int len = varint(in), v = varint(in);
                    for (int k = 0; k < len; k++) grid[base + y++] = (short) v;
                }
            }
        }
        int bes = in.readUnsignedShort();
        for (int i = 0; i < bes; i++) {
            int type = in.readUnsignedByte();
            int x = in.readUnsignedShort(), y = in.readUnsignedShort(), z = in.readUnsignedShort();
            if (type == 1) {
                chests.add(new Chest(x, y, z, in.readUTF()));
            } else {
                String[] lines = new String[4];
                for (int k = 0; k < 4; k++) lines[k] = in.readUTF();
                signs.add(new Sign(x, y, z, lines));
            }
        }
        rally = new int[]{in.readUnsignedShort(), in.readUnsignedShort(), in.readUnsignedShort()};
        int nf = in.readUnsignedShort();
        for (int i = 0; i < nf; i++) fires.add(new int[]{in.readUnsignedShort(), in.readUnsignedShort(), in.readUnsignedShort()});
        int ns = in.readUnsignedShort();
        for (int i = 0; i < ns; i++) {
            spawns.add(new Spawn(in.readUnsignedShort(), in.readUnsignedShort(), in.readUnsignedShort(),
                    in.readUnsignedByte(), in.readUnsignedShort()));
        }
        boolean v2 = magic[3] == '2' || magic[3] == '3';
        if (v2) {
            beltWidth = in.readUnsignedShort();
            belt = new byte[w * d];
            in.readFully(belt);
        } else {
            beltWidth = 0;
            belt = new byte[w * d];
        }
        treeZone = new java.util.BitSet(w * d);
        if (magic[3] == '3') {
            int nb = in.readUnsignedShort();
            for (int i = 0; i < nb; i++) blockData.add(new BlockData(in.readUnsignedShort(), in.readUnsignedShort(), in.readUnsignedShort(), in.readUTF()));
            int ne = in.readUnsignedShort();
            for (int i = 0; i < ne; i++) {
                int kind = in.readUnsignedByte();
                int x = in.readUnsignedShort(), y = in.readUnsignedShort(), z = in.readUnsignedShort();
                int f = in.readUnsignedByte();
                String id = in.readUTF();
                int rot = in.readUnsignedByte();
                decos.add(new Deco(kind, x, y, z, f, id, rot));
            }
            int nt = in.readUnsignedShort();
            for (int i = 0; i < nt; i++) {
                Tree t = new Tree(in.readUnsignedShort(), in.readUnsignedShort(), in.readUnsignedShort(), in.readUnsignedByte());
                trees.add(t);
                for (int dx = -4; dx <= 4; dx++)
                    for (int dz = -4; dz <= 4; dz++) {
                        int tx = t.x() + dx, tz = t.z() + dz;
                        if (tx >= 0 && tz >= 0 && tx < w && tz < d) treeZone.set(tx * d + tz);
                    }
            }
        }
        BplaThreat.LOG.info("Майдан: данных блоков {}, картин и рамок {}, деревьев {}", blockData.size(), decos.size(), trees.size());
        BplaThreat.LOG.info("Майдан загружен: {}x{}x{}, палитра {}, сундуков {}, табличек {}, людей {}",
                w, h, d, n, chests.size(), signs.size(), spawns.size());
    }

    /** "minecraft:oak_stairs[facing=east,half=bottom]" → BlockState. */
    public static BlockState parseState(String s) {
        String name = s, props = null;
        int b = s.indexOf('[');
        if (b >= 0) {
            name = s.substring(0, b);
            props = s.substring(b + 1, s.length() - 1);
        }
        Optional<Block> block = BuiltInRegistries.BLOCK.getOptional(Identifier.parse(name));
        if (block.isEmpty()) {
            BplaThreat.LOG.warn("Майдан: неизвестный блок {}", name);
            return Blocks.STONE.defaultBlockState();
        }
        BlockState state = block.get().defaultBlockState();
        if (props != null && !props.isEmpty()) {
            for (String kv : props.split(",")) {
                String[] p = kv.split("=");
                if (p.length != 2) continue;
                Property<?> prop = block.get().getStateDefinition().getProperty(p[0]);
                if (prop != null) state = with(state, prop, p[1]);
            }
        }
        return state;
    }

    private static <T extends Comparable<T>> BlockState with(BlockState s, Property<T> p, String v) {
        return p.getValue(v).map(val -> s.setValue(p, val)).orElse(s);
    }
}
