package com.bpla.threat;

import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;

import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Замер нагрузки: длительность каждого серверного такта (последние 200) и доля мода по разделам
 * (облавы, учебка, Майдан, угрозы…). /bpla perf &lt;метка&gt; пишет в лог строку PERF и сбрасывает счётчики.
 */
public final class Perf {
    private Perf() {
    }

    private static final int N = 200;
    private static final long[] TICKS = new long[N];
    private static int count, pos;
    private static long tickStart;
    private static final Map<String, long[]> SECTIONS = new LinkedHashMap<>();   // имя → {сумма нс, число вызовов}

    public static void startTick() {
        tickStart = System.nanoTime();
    }

    /** Сколько наносекунд уже идёт текущий такт. */
    public static long spent() {
        return tickStart == 0 ? 0 : System.nanoTime() - tickStart;
    }

    public static void endTick() {
        if (tickStart == 0) return;
        TICKS[pos] = System.nanoTime() - tickStart;
        pos = (pos + 1) % N;
        if (count < N) count++;
    }

    /** Выполнить раздел и учесть его время. */
    public static void section(String name, Runnable r) {
        long t0 = System.nanoTime();
        try {
            r.run();
        } finally {
            long[] a = SECTIONS.computeIfAbsent(name, k -> new long[2]);
            a[0] += System.nanoTime() - t0;
            a[1]++;
        }
    }

    /** Учесть уже измеренное время (горячие места: ИИ работников ТЦК, протестующих). */
    public static void add(String name, long nanos) {
        long[] a = SECTIONS.computeIfAbsent(name, k -> new long[2]);
        a[0] += nanos;
        a[1]++;
    }

    public static String report(MinecraftServer server, String label) {
        long[] t = Arrays.copyOf(TICKS, count);
        Arrays.sort(t);
        double avg = 0;
        for (long v : t) avg += v;
        avg = count == 0 ? 0 : avg / count / 1e6;
        double p95 = count == 0 ? 0 : t[Math.min(count - 1, (int) (count * 0.95))] / 1e6;
        double max = count == 0 ? 0 : t[count - 1] / 1e6;
        StringBuilder sb = new StringBuilder(String.format(java.util.Locale.ROOT, "PERF %s ticks=%d mspt_avg=%.2f p95=%.2f max=%.2f | mod:", label, count, avg, p95, max));
        for (Map.Entry<String, long[]> e : SECTIONS.entrySet()) {
            long[] a = e.getValue();
            if (a[1] == 0) continue;
            sb.append(String.format(java.util.Locale.ROOT, " %s=%.3f", e.getKey(), a[0] / 1e6 / Math.max(1, count)));   // мс за такт
        }
        // сколько наших существ в загруженном мире
        int tcc = 0, prot = 0, drones = 0, all = 0;
        for (ServerLevel l : server.getAllLevels()) {
            for (Entity e : l.getAllEntities()) {
                all++;
                if (e instanceof com.bpla.threat.entity.TccEntity) tcc++;
                else if (e instanceof com.bpla.threat.entity.ProtesterEntity) prot++;
                else if (e instanceof com.bpla.threat.entity.DroneEntity) drones++;
            }
        }
        sb.append(String.format(" | entities=%d tcc=%d protesters=%d drones=%d", all, tcc, prot, drones));
        count = 0;
        pos = 0;
        SECTIONS.clear();
        return sb.toString();
    }
}
