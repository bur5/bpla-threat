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
                line = line.trim();
                if (line.isEmpty() || line.startsWith("#")) continue;               // комментарии и пустые строки
                try {
                    add(line);
                } catch (Exception e) {                                              // одна кривая строка не убирает остальные треки
                    BplaThreat.LOG.warn("concerts.txt: пропускаю строку «{}»: {}", line, e.toString());
                }
            }
        } catch (Exception e) {
            BplaThreat.LOG.warn("concerts.txt: " + e);
        }
        BplaThreat.LOG.info("BPLA Threat: концертных треков {}", TRACKS.size());
    }

    /** Строка: «номер секунды bpm название». Секунды можно не знать: 0 или auto — длину мод возьмёт из самого .ogg. */
    private static void add(String line) {
        String[] p = line.split("\\s+", 4);
        if (p.length < 3) throw new IllegalArgumentException("нужно минимум «номер секунды bpm»");
        int n = Integer.parseInt(p[0]);
        for (Track t : TRACKS) if (t.n() == n) throw new IllegalArgumentException("номер " + n + " уже есть");
        double listed = p[1].equalsIgnoreCase("auto") ? 0 : Double.parseDouble(p[1]);
        int bpm = Integer.parseInt(p[2]);
        String title = p.length > 3 ? p[3] : "";
        // сам файл: длина и каналы (если файл заменили своей музыкой, а concerts.txt не обновили)
        String file = "/assets/bpla_threat/sounds/music/concert_" + n + ".ogg";
        OggInfo info = OggInfo.read(file);
        double seconds = listed;
        if (info == null) {
            BplaThreat.LOG.warn("Концерт {}: нет файла {} или это не Ogg Vorbis — номер будет без музыки", n, file);
        } else {
            if (info.seconds() > 1 && (listed <= 0 || Math.abs(info.seconds() - listed) > 2)) {
                if (listed > 0) BplaThreat.LOG.info("Концерт {}: в concerts.txt {} с, у файла {} с — беру длину файла", n, listed, String.format("%.1f", info.seconds()));
                seconds = info.seconds();
            }
            if (info.channels() != 1)
                BplaThreat.LOG.warn("Концерт {}: файл стерео ({} канала) — в Minecraft его будет слышно везде одинаково. Сохрани трек в моно.", n, info.channels());
        }
        if (seconds <= 0) seconds = 60;
        Identifier id = BplaThreat.id("concert.track_" + n);
        SoundEvent s = Registry.register(BuiltInRegistries.SOUND_EVENT, id, SoundEvent.createVariableRangeEvent(id));
        TRACKS.add(new Track(n, s, id, (int) Math.ceil(seconds), bpm, title));
    }
}
