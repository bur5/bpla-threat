package com.bpla.threat.item;

import com.bpla.threat.ModEntities;
import com.bpla.threat.ModItems;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.projectile.throwableitemprojectile.ThrowableItemProjectile;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.BaseFireBlock;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;

/** Брошенный коктейль Молотова: при ударе разбивается и поджигает область ~3x3 и всех в ней. */
public class MolotovEntity extends ThrowableItemProjectile {
    public MolotovEntity(EntityType<? extends ThrowableItemProjectile> type, Level level) {
        super(type, level);
    }

    public MolotovEntity(Level level, LivingEntity owner, ItemStack stack) {
        super(ModEntities.MOLOTOV, owner, level, stack);
    }

    @Override
    protected Item getDefaultItem() {
        return ModItems.MOLOTOV;
    }

    @Override
    protected void onHit(HitResult hit) {
        super.onHit(hit);
        if (!(this.level() instanceof ServerLevel level)) return;
        Vec3 p = hit.getLocation();
        BlockPos center = BlockPos.containing(p);
        level.playSound(null, p.x, p.y, p.z, SoundEvents.GLASS_BREAK, SoundSource.NEUTRAL, 1.2f, 0.9f);
        level.playSound(null, p.x, p.y, p.z, SoundEvents.FIRECHARGE_USE, SoundSource.NEUTRAL, 1.5f, 0.8f);
        level.sendParticles(ParticleTypes.FLAME, p.x, p.y + 0.3, p.z, 60, 1.2, 0.4, 1.2, 0.04);
        level.sendParticles(ParticleTypes.LARGE_SMOKE, p.x, p.y + 0.5, p.z, 15, 1.0, 0.5, 1.0, 0.02);
        // огонь ставим только там, где бросивший и сам мог бы его поставить: не в защите спавна и не в режиме приключений
        net.minecraft.world.entity.Entity thrower = this.getOwner();
        boolean mayBuild = !(thrower instanceof net.minecraft.world.entity.player.Player pl) || pl.getAbilities().mayBuild;
        // огонь: 3x3 и немного разлива по краям
        for (int dx = -2; dx <= 2; dx++) {
            for (int dz = -2; dz <= 2; dz++) {
                boolean edge = Math.abs(dx) == 2 || Math.abs(dz) == 2;
                if (edge && this.random.nextFloat() < 0.6f) continue;
                for (int dy = 1; dy >= -2; dy--) {
                    BlockPos fp = center.offset(dx, dy, dz);
                    if (!mayBuild || thrower != null && !level.mayInteract(thrower, fp)) continue;
                    if (level.getBlockState(fp).isAir() && BaseFireBlock.canBePlacedAt(level, fp, net.minecraft.core.Direction.UP)) {
                        level.setBlock(fp, BaseFireBlock.getState(level, fp), 11);
                        break;
                    }
                }
            }
        }
        for (LivingEntity e : level.getEntitiesOfClass(LivingEntity.class, this.getBoundingBox().inflate(2.5))) {
            e.igniteForSeconds(6f);
        }
        this.discard();
    }
}
