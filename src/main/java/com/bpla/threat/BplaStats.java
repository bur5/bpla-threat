package com.bpla.threat;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.phys.Vec3;

import java.io.Reader;
import java.io.Writer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/** Статистика: хранится в папке мира, файл bpla_stats.json. */
public final class BplaStats {
    private BplaStats() {
    }

    public static class PlayerStats {
        public String name = "";
        public int dronesShot;      // сбил сам (стрела, меч и т.д.)
        public int dronesShotAA;    // сбило ПВО рядом с игроком
        public int dronesJammed;    // подавил громоотвод рядом с игроком
        public int alerts;          // пережил тревог
        public int falseAlarms;
        public int ballistic;       // пережил баллистику
        public int shelter;         // раз был в укрытии во время тревоги
        public int deathsByDrone;
        public int volunteer;       // обменов у волонтёров
        public int liberated;       // освобождено жителей от ТЦК
        public int tccEscapes;      // вырвался от конвоира
        public int tccCaught;       // увезли в бусе
        public int campEscapes;     // побегов из учебки
        public java.util.List<String> discs = new java.util.ArrayList<>();   // собранные пластинки

        public int totalDown() {
            return dronesShot + dronesShotAA;
        }
    }

    public static class Global {
        public int alerts;
        public int drones;
        public int dronesDown;
        public int dronesJammed;
        public int missiles;
        public int missilesIntercepted;
        /** Расписание (игровое время мира). */
        public long nextSmallWave;
        public long nextBigAttack;
    }

    public static class Data {
        public Global global = new Global();
        public Map<String, PlayerStats> players = new HashMap<>();
    }

    private static final Gson GSON = new GsonBuilder().setPrettyPrinting().create();
    private static Data data = new Data();
    private static boolean dirty;
    private static Path file;

    public static void load(MinecraftServer server) {
        file = server.getWorldPath(LevelResource.ROOT).resolve("bpla_stats.json");
        data = new Data();
        try {
            if (Files.exists(file)) {
                try (Reader r = Files.newBufferedReader(file)) {
                    Data d = GSON.fromJson(r, Data.class);
                    if (d != null) data = d;
                }
            }
        } catch (Exception e) {
            BplaThreat.LOG.error("Не удалось прочитать bpla_stats.json", e);
            // испорченный файл не затираем пустой статистикой при следующем сохранении — откладываем копию
            try {
                Files.copy(file, file.resolveSibling("bpla_stats.json.broken"), java.nio.file.StandardCopyOption.REPLACE_EXISTING);
            } catch (Exception ignored) {
            }
        }
        if (data.global == null) data.global = new Global();
        if (data.players == null) data.players = new HashMap<>();
    }

    public static void save() {
        if (file == null) return;
        // пишем во временный файл и подменяем: падение сервера посреди записи не оставит обрезанный JSON
        Path tmp = file.resolveSibling("bpla_stats.json.tmp");
        try {
            try (Writer w = Files.newBufferedWriter(tmp)) {
                GSON.toJson(data, w);
            }
            try {
                Files.move(tmp, file, java.nio.file.StandardCopyOption.REPLACE_EXISTING, java.nio.file.StandardCopyOption.ATOMIC_MOVE);
            } catch (java.nio.file.AtomicMoveNotSupportedException e) {
                Files.move(tmp, file, java.nio.file.StandardCopyOption.REPLACE_EXISTING);
            }
            dirty = false;
        } catch (Exception e) {
            BplaThreat.LOG.error("Не удалось сохранить bpla_stats.json", e);
        }
    }

    public static void tick(MinecraftServer server) {
        if (dirty && server.getTickCount() % 600 == 0) save();
    }

    public static void markDirty() {
        dirty = true;
    }

    public static Global global() {
        dirty = true;
        return data.global;
    }

    public static PlayerStats player(Player p) {
        dirty = true;
        PlayerStats s = data.players.computeIfAbsent(p.getUUID().toString(), k -> new PlayerStats());
        s.name = p.getName().getString();
        return s;
    }

    public static PlayerStats find(String nameOrUuid) {
        for (Map.Entry<String, PlayerStats> e : data.players.entrySet()) {
            if (e.getValue().name.equalsIgnoreCase(nameOrUuid) || e.getKey().equals(nameOrUuid)) return e.getValue();
        }
        return null;
    }

    public static Map<String, PlayerStats> all() {
        return data.players;
    }

    // ================= События =================

    public static void onAlertStarted(MinecraftServer server) {
        global().alerts++;
    }

    private static ServerPlayer nearestPlayer(ServerLevel level, Vec3 pos, double range) {
        ServerPlayer best = null;
        double bd = range * range;
        for (ServerPlayer p : level.players()) {
            double d = p.distanceToSqr(pos);
            if (d < bd && !p.isSpectator()) {
                bd = d;
                best = p;
            }
        }
        return best;
    }

    public static void onDroneDown(ServerLevel level, Vec3 pos, Player killer, boolean byAA, boolean jammed) {
        ModDiscs.maybeDrop(level, pos, BplaConfig.get().discChanceDrone);
        Global g = global();
        g.dronesDown++;
        if (jammed) g.dronesJammed++;
        ServerPlayer credit = killer instanceof ServerPlayer sp ? sp : nearestPlayer(level, pos, 64);
        if (credit == null) return;
        PlayerStats s = player(credit);
        if (jammed) {
            s.dronesJammed++;
            Achievements.award(credit, "jammer");
            return;
        }
        if (killer != null && !byAA) s.dronesShot++;
        else s.dronesShotAA++;
        int total = s.totalDown();
        Achievements.award(credit, "shot_down");
        if (total >= 10) Achievements.award(credit, "ace");
        if (total >= 100) Achievements.award(credit, "sky_shield");
    }

    public static void onDroneJammed(ServerLevel level, Vec3 pos) {
        ServerPlayer p = nearestPlayer(level, pos, 64);
        if (p != null) Achievements.award(p, "jammer");
    }

    /** Дрон взорвался на антидроновой сетке. */
    public static void onDroneCaughtByNet(ServerLevel level, Vec3 pos) {
        ThreatManager.onDroneNet(level);
    }

    public static UUID uuidOf(Player p) {
        return p.getUUID();
    }
}
