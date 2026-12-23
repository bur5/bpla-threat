package com.bpla.threat.shelter;

import net.minecraft.core.BlockPos;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Explosion;
import net.minecraft.world.level.ExplosionDamageCalculator;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.material.FluidState;

import java.util.List;
import java.util.Optional;

/**
 * Взрывы дронов и ракет не пробивают укрытия в деревнях: блоки постройки непробиваемы и заслоняют то, что за ними.
 * Грунт над укрытием и всё вокруг разрушается как обычно.
 */
public final class ShelterBlastShield extends ExplosionDamageCalculator {
    private final List<Shelter> near;

    private ShelterBlastShield(List<Shelter> near) {
        this.near = near;
    }

    /** null — рядом нет укрытий, взрыв считается как обычно. */
    public static ExplosionDamageCalculator at(Level level, double x, double y, double z) {
        List<Shelter> near = VillageShelters.near(level, x, y, z, 32);
        return near.isEmpty() ? null : new ShelterBlastShield(near);
    }

    private boolean hull(BlockPos p) {
        for (Shelter s : near) if (s.code(p.getX(), p.getY(), p.getZ()) == ShelterBlueprint.BLOCK) return true;
        return false;
    }

    @Override
    public Optional<Float> getBlockExplosionResistance(Explosion explosion, BlockGetter level, BlockPos pos, BlockState state, FluidState fluid) {
        if (!state.isAir() && hull(pos)) return Optional.of(1200f);
        return super.getBlockExplosionResistance(explosion, level, pos, state, fluid);
    }

    /** Кто внизу, в зале, — того не ранит и не отбросит, даже если ударило прямо в проём. */
    @Override
    public boolean shouldDamageEntity(Explosion explosion, Entity entity) {
        return !VillageShelters.inside(entity) && super.shouldDamageEntity(explosion, entity);
    }

    @Override
    public float getKnockbackMultiplier(Entity entity) {
        return VillageShelters.inside(entity) ? 0f : super.getKnockbackMultiplier(entity);
    }

    @Override
    public boolean shouldBlockExplode(Explosion explosion, BlockGetter level, BlockPos pos, BlockState state, float power) {
        return !hull(pos) && super.shouldBlockExplode(explosion, level, pos, state, power);
    }
}
