package com.bpla.threat.item;

import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;

/** Коктейль Молотова: бросается как взрывное зелье. */
public class MolotovItem extends Item {
    public MolotovItem(Properties props) {
        super(props);
    }

    @Override
    public InteractionResult use(Level level, Player player, InteractionHand hand) {
        ItemStack stack = player.getItemInHand(hand);
        level.playSound(null, player.getX(), player.getY(), player.getZ(), SoundEvents.SPLASH_POTION_THROW,
                SoundSource.PLAYERS, 0.6f, 0.6f);
        if (!level.isClientSide()) {
            MolotovEntity m = new MolotovEntity(level, player, stack.copyWithCount(1));
            m.shootFromRotation(player, player.getXRot(), player.getYRot(), -10f, 0.85f, 1.0f);
            level.addFreshEntity(m);
        }
        if (!player.getAbilities().instabuild) stack.shrink(1);
        return InteractionResult.SUCCESS;
    }
}
