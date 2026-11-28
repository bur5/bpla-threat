package com.bpla.threat;

import com.bpla.threat.item.MolotovItem;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.item.Item;

public final class ModItems {
    private ModItems() {
    }

    public static final ResourceKey<Item> MOLOTOV_KEY = ResourceKey.create(Registries.ITEM, BplaThreat.id("molotov"));
    public static final Item MOLOTOV = Registry.register(BuiltInRegistries.ITEM, MOLOTOV_KEY,
            new MolotovItem(new Item.Properties().setId(MOLOTOV_KEY).stacksTo(16)));

    public static void init() {
    }
}
