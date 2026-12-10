package com.bpla.threat;

import com.bpla.threat.entity.DroneEntity;
import com.bpla.threat.entity.MissileEntity;
import com.bpla.threat.entity.ProtesterEntity;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.MobCategory;

public class ModEntities {
    private static <T extends net.minecraft.world.entity.Entity> EntityType<T> register(String name, EntityType.Builder<T> builder) {
        ResourceKey<EntityType<?>> key = ResourceKey.create(Registries.ENTITY_TYPE, BplaThreat.id(name));
        return Registry.register(BuiltInRegistries.ENTITY_TYPE, key, builder.build(key));
    }

    public static final EntityType<DroneEntity> DRONE = register("drone",
            EntityType.Builder.<DroneEntity>of(DroneEntity::new, MobCategory.MONSTER).sized(1.5f, 0.5f).clientTrackingRange(10));

    public static final EntityType<MissileEntity> MISSILE = register("missile",
            EntityType.Builder.<MissileEntity>of(MissileEntity::new, MobCategory.MISC).sized(0.6f, 2.2f).clientTrackingRange(16).updateInterval(1));

    public static final EntityType<ProtesterEntity> PROTESTER = register("protester",
            EntityType.Builder.<ProtesterEntity>of(ProtesterEntity::new, MobCategory.MISC).sized(0.6f, 1.95f).clientTrackingRange(6));

    public static final EntityType<com.bpla.threat.item.MolotovEntity> MOLOTOV = register("molotov",
            EntityType.Builder.<com.bpla.threat.item.MolotovEntity>of(com.bpla.threat.item.MolotovEntity::new, MobCategory.MISC)
                    .sized(0.25f, 0.25f).clientTrackingRange(4).updateInterval(10));

    public static final EntityType<com.bpla.threat.entity.TccEntity> TCC = register("tcc",
            EntityType.Builder.<com.bpla.threat.entity.TccEntity>of(com.bpla.threat.entity.TccEntity::new, MobCategory.MISC)
                    .sized(0.6f, 1.95f).clientTrackingRange(8));

    public static final EntityType<com.bpla.threat.entity.BusEntity> BUS = register("bus",
            EntityType.Builder.<com.bpla.threat.entity.BusEntity>of(com.bpla.threat.entity.BusEntity::new, MobCategory.MISC)
                    .sized(2.0f, 2.2f).clientTrackingRange(12).updateInterval(1));

    public static final EntityType<com.bpla.threat.entity.PerformerEntity> PERFORMER = register("performer",
            EntityType.Builder.<com.bpla.threat.entity.PerformerEntity>of(com.bpla.threat.entity.PerformerEntity::new, MobCategory.MISC)
                    .sized(0.6f, 1.95f).clientTrackingRange(10));

    public static void init() {
    }
}
