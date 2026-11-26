package com.bpla.threat;

import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.sounds.SoundEvent;

public class ModSounds {
    public static final SoundEvent DRONE_BUZZ = register("drone.buzz");
    public static final SoundEvent DRONE_HURT = register("drone.hurt");
    public static final SoundEvent DRONE_DEATH = register("drone.death");
    public static final SoundEvent DRONE_SONG = register("drone.song");
    public static final SoundEvent ALERT_SIREN = register("alert.siren");
    public static final SoundEvent ALERT_CLEAR = register("alert.clear");

    private static SoundEvent register(String name) {
        Identifier id = BplaThreat.id(name);
        return Registry.register(BuiltInRegistries.SOUND_EVENT, id, SoundEvent.createVariableRangeEvent(id));
    }

    public static void init() {
    }
}
