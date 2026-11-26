package com.bpla.threat;

import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.entity.item.FallingBlockEntity;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.phys.Vec3;

import java.util.concurrent.ThreadLocalRandom;

/** Визуальные эффекты: взрыв в небе, обломки, вспышка перехвата. */
public final class Effects {
    private Effects() {
    }

    /** Подрыв в воздухе: вспышка, дым, далёкий хлопок. Блоки не ломаются. */
    public static void airBurst(ServerLevel level, Vec3 p, boolean debris, float scale) {
        level.sendParticles(ParticleTypes.EXPLOSION_EMITTER, p.x, p.y, p.z, 1, 0, 0, 0, 0);
        level.sendParticles(ParticleTypes.EXPLOSION, p.x, p.y, p.z, (int) (8 * scale), scale, scale, scale, 0.1);
        level.sendParticles(ParticleTypes.LARGE_SMOKE, p.x, p.y, p.z, (int) (40 * scale), scale, scale, scale, 0.06);
        level.sendParticles(ParticleTypes.FLAME, p.x, p.y, p.z, (int) (30 * scale), scale * 0.8, scale * 0.8, scale * 0.8, 0.1);
        float vol = (float) (BplaConfig.get().skyBoomRange / 16.0);
        level.playSound(null, p.x, p.y, p.z, ModSounds.SKY_BOOM, SoundSource.HOSTILE, vol,
                0.9f + ThreadLocalRandom.current().nextFloat() * 0.2f);
        if (debris) spawnDebris(level, p);
    }

    /** Горящие обломки: падающий огонь, который при приземлении может поджечь траву. */
    public static void spawnDebris(ServerLevel level, Vec3 p) {
        if (!BplaConfig.get().debrisFire) return;
        ThreadLocalRandom r = ThreadLocalRandom.current();
        int n = 2 + r.nextInt(3);
        for (int i = 0; i < n; i++) {
            BlockPos bp = BlockPos.containing(p.x + r.nextDouble(-1, 1), p.y + r.nextDouble(0, 1), p.z + r.nextDouble(-1, 1));
            if (!level.getBlockState(bp).isAir()) continue; // fall() убирает блок на месте — трогаем только воздух
            FallingBlockEntity fb = FallingBlockEntity.fall(level, bp, Blocks.FIRE.defaultBlockState());
            fb.dropItem = false;
            fb.setDeltaMovement(r.nextDouble(-0.25, 0.25), r.nextDouble(0, 0.2), r.nextDouble(-0.25, 0.25));
        }
    }

    /** Разрыв зенитной ракеты рядом с целью. */
    public static void interceptFlash(ServerLevel level, Vec3 p) {
        level.sendParticles(ParticleTypes.FIREWORK, p.x, p.y, p.z, 40, 0.6, 0.6, 0.6, 0.15);
        level.sendParticles(ParticleTypes.EXPLOSION, p.x, p.y, p.z, 3, 0.5, 0.5, 0.5, 0.05);
    }
}
