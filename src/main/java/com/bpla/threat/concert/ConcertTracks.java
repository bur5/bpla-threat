package com.bpla.threat.concert;

import com.bpla.threat.BplaThreat;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.sounds.SoundEvent;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/** Треки концертов: assets/bpla_threat/concerts.txt (пишет tools/concert/gen_concert.py) → звуки concert.track_N. */
public final class ConcertTracks {
    private ConcertTracks() {
    }

    public record Track(int n, SoundEvent sound, Identifier id, int seconds, int bpm, String title) {
        /** Тиков на долю (120 BPM → 10). */
        public double ticksPerBeat() {
            return 1200.0 / Math.max(40, bpm);
        }
    }

    public static final List<Track> TRACKS = new ArrayList<>();

    public static void init() {
        try (InputStream in = ConcertTracks.class.getResourceAsStream("/assets/bpla_threat/concerts.txt")) {
            if (in == null) return;
            BufferedReader r = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8));
            String line;
            while ((line = r.readLine()) != null) {
                String[] p = line.trim().split(" ", 4);
                if (p.length < 3) continue;
                int n = Integer.parseInt(p[0]);
                Identifier id = BplaThreat.id("concert.track_" + n);
                SoundEvent s = Registry.register(BuiltInRegistries.SOUND_EVENT, id, SoundEvent.createVariableRangeEvent(id));
                TRACKS.add(new Track(n, s, id, (int) Math.ceil(Double.parseDouble(p[1])), Integer.parseInt(p[2]), p.length > 3 ? p[3] : ""));
            }
        } catch (Exception e) {
            BplaThreat.LOG.warn("concerts.txt: " + e);
        }
    }
}
