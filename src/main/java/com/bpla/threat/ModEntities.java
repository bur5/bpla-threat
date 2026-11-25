package com.bpla.threat;

import com.bpla.threat.entity.DroneEntity;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.MobCategory;

public class ModEntities {
    public static final ResourceKey<EntityType<?>> DRONE_KEY =
            ResourceKey.create(Registries.ENTITY_TYPE, BplaThreat.id("drone"));

    public static final EntityType<DroneEntity> DRONE = Registry.register(
            BuiltInRegistries.ENTITY_TYPE,
            DRONE_KEY,
            EntityType.Builder.<DroneEntity>of(DroneEntity::new, MobCategory.MONSTER)
                    .sized(1.5f, 0.5f)
                    .clientTrackingRange(10)
                    .build(DRONE_KEY)
    );

    public static void init() {
    }
}
