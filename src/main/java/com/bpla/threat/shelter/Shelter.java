package com.bpla.threat.shelter;

import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.block.Rotation;

/** Построенное укрытие: где стоит и как повёрнуто. origin — нижний угол (min x, y, z) уже повёрнутой постройки. */
public final class Shelter {
    public final String dim;
    public final ShelterKind kind;
    public final BlockPos origin;
    public final Rotation rot;
    public final String wood;
    private final ShelterBlueprint bp;
    private final int sx, sz;
    /** Точка перед входом (на поверхности) и нижняя площадка лестницы. */
    public final BlockPos entrance, landing;

    public Shelter(String dim, ShelterKind kind, BlockPos origin, Rotation rot, String wood) {
        this.dim = dim;
        this.kind = kind;
        this.origin = origin;
        this.rot = rot;
        this.wood = wood;
        this.bp = ShelterBlueprint.of(kind);
        boolean turned = rot == Rotation.CLOCKWISE_90 || rot == Rotation.COUNTERCLOCKWISE_90;
        this.sx = turned ? bp.d : bp.w;
        this.sz = turned ? bp.w : bp.d;
        this.entrance = world(bp.approach);
        this.landing = world(bp.landing);
    }

    /** Угол постройки, при котором точка перед входом окажется в approach. */
    static BlockPos originFor(ShelterBlueprint bp, BlockPos approach, Rotation rot) {
        int[] o = turn(bp, bp.approach[0], bp.approach[2], rot);
        return approach.offset(-o[0], -bp.approach[1], -o[1]);
    }

    /** (x, z) чертежа → смещение в мире от origin. */
    static int[] turn(ShelterBlueprint bp, int x, int z, Rotation rot) {
        return switch (rot) {
            case NONE -> new int[]{x, z};
            case CLOCKWISE_90 -> new int[]{bp.d - 1 - z, x};
            case CLOCKWISE_180 -> new int[]{bp.w - 1 - x, bp.d - 1 - z};
            case COUNTERCLOCKWISE_90 -> new int[]{z, bp.w - 1 - x};
        };
    }

    public ShelterBlueprint blueprint() {
        return bp;
    }

    public BlockPos world(int... p) {
        int[] o = turn(bp, p[0], p[2], rot);
        return origin.offset(o[0], p[1], o[1]);
    }

    /** Точка чертежа (дробные координаты) → мир. */
    double[] point(double x, double y, double z) {
        double[] o = switch (rot) {
            case NONE -> new double[]{x, z};
            case CLOCKWISE_90 -> new double[]{bp.d - z, x};
            case CLOCKWISE_180 -> new double[]{bp.w - x, bp.d - z};
            case COUNTERCLOCKWISE_90 -> new double[]{z, bp.w - x};
        };
        return new double[]{origin.getX() + o[0], origin.getY() + y, origin.getZ() + o[1]};
    }

    /** Клетка чертежа по мировым координатам (KEEP — вне постройки). */
    public byte code(int wx, int wy, int wz) {
        int lx = wx - origin.getX(), y = wy - origin.getY(), lz = wz - origin.getZ();
        if (lx < 0 || lz < 0 || y < 0 || lx >= sx || lz >= sz || y >= bp.h) return ShelterBlueprint.KEEP;
        return switch (rot) {
            case NONE -> bp.code(lx, y, lz);
            case CLOCKWISE_90 -> bp.code(lz, y, bp.d - 1 - lx);
            case CLOCKWISE_180 -> bp.code(bp.w - 1 - lx, y, bp.d - 1 - lz);
            case COUNTERCLOCKWISE_90 -> bp.code(bp.w - 1 - lz, y, lx);
        };
    }

    /** Где находится стоящее здесь существо: SAFE — в зале, STAIR — на лестнице, иначе KEEP. Ступени и лавки — полублоки, поэтому смотрим и на клетку выше. */
    public byte where(double x, double y, double z) {
        int bx = (int) Math.floor(x), by = (int) Math.floor(y + 0.05), bz = (int) Math.floor(z);
        byte a = code(bx, by, bz);
        if (a == ShelterBlueprint.BLOCK) a = code(bx, by + 1, bz);
        // малыш забрался на нижние нары, взрослый прижался к лавке: сама клетка занята мебелью — смотрим на соседние
        if (a == ShelterBlueprint.BLOCK)
            for (int k = 0; k < 4 && a == ShelterBlueprint.BLOCK; k++) {
                byte n = code(bx + (k == 0 ? 1 : k == 1 ? -1 : 0), by, bz + (k == 2 ? 1 : k == 3 ? -1 : 0));
                if (n == ShelterBlueprint.SAFE || n == ShelterBlueprint.STAIR) a = n;
            }
        return a == ShelterBlueprint.SAFE || a == ShelterBlueprint.STAIR ? a : ShelterBlueprint.KEEP;
    }

    CompoundTag save() {
        CompoundTag t = new CompoundTag();
        t.putString("dim", dim);
        t.putString("kind", kind.file);
        t.putInt("x", origin.getX());
        t.putInt("y", origin.getY());
        t.putInt("z", origin.getZ());
        t.putInt("rot", rot.ordinal());
        t.putString("wood", wood);
        return t;
    }

    static Shelter load(CompoundTag t) {
        return new Shelter(t.getStringOr("dim", "minecraft:overworld"), ShelterKind.byName(t.getStringOr("kind", "cellar")),
                new BlockPos(t.getIntOr("x", 0), t.getIntOr("y", 0), t.getIntOr("z", 0)),
                Rotation.values()[Math.floorMod(t.getIntOr("rot", 0), 4)], t.getStringOr("wood", "oak"));
    }

    @Override
    public String toString() {
        return (kind == ShelterKind.BIG ? "убежище" : "погреб") + " " + entrance.getX() + " " + entrance.getY() + " " + entrance.getZ();
    }
}
