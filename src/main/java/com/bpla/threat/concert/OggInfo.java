package com.bpla.threat.concert;

import java.io.InputStream;

/**
 * Минимальное чтение заголовка Ogg Vorbis из ресурсов мода: число каналов, частота и длительность.
 * Нужно, чтобы владелец мог просто подменить .ogg своей музыкой: длину номера мод узнаёт сам,
 * а про стерео (в Minecraft стерео-звук не позиционный — слышно везде одинаково) пишет предупреждение в лог.
 */
public record OggInfo(int channels, int sampleRate, double seconds) {

    /** null — файла нет или это не Ogg Vorbis (например, Opus или переименованный mp3). */
    public static OggInfo read(String resourcePath) {
        try (InputStream in = OggInfo.class.getResourceAsStream(resourcePath)) {
            if (in == null) return null;
            byte[] d = in.readAllBytes();
            if (d.length < 64 || d[0] != 'O' || d[1] != 'g' || d[2] != 'g' || d[3] != 'S') return null;
            int h = indexOf(d, new byte[]{1, 'v', 'o', 'r', 'b', 'i', 's'}, 0, Math.min(d.length, 512));
            if (h < 0 || h + 16 > d.length) return null;
            int channels = d[h + 11] & 0xff;
            int rate = (int) le(d, h + 12, 4);
            if (channels <= 0 || rate <= 0) return null;
            // длина = позиция (в сэмплах) последней страницы Ogg / частота
            long granule = -1;
            for (int i = d.length - 27; i >= 0; i--) {
                if (d[i] == 'O' && d[i + 1] == 'g' && d[i + 2] == 'g' && d[i + 3] == 'S' && d[i + 4] == 0) {
                    granule = le(d, i + 6, 8);
                    if (granule > 0) break;
                }
            }
            return new OggInfo(channels, rate, granule > 0 ? granule / (double) rate : 0);
        } catch (Exception e) {
            return null;
        }
    }

    private static long le(byte[] d, int off, int n) {
        long v = 0;
        for (int i = n - 1; i >= 0; i--) v = (v << 8) | (d[off + i] & 0xffL);
        return v;
    }

    private static int indexOf(byte[] d, byte[] pat, int from, int to) {
        outer:
        for (int i = from; i + pat.length <= to; i++) {
            for (int j = 0; j < pat.length; j++) if (d[i + j] != pat[j]) continue outer;
            return i;
        }
        return -1;
    }
}
