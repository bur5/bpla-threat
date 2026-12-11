package com.bpla.threat;

import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Rarity;
import net.minecraft.world.phys.Vec3;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Пластинки с музыкой. Список берётся из assets/bpla_threat/discs.txt (его пишет tools/discs/gen_discs.py),
 * поэтому число пластинок меняется без правки кода. Для каждой: звук music.disc_N и предмет music_disc_N,
 * проигрываемый в проигрывателе (песня — data/bpla_threat/jukebox_song/disc_N.json).
 */
public final class ModDiscs {
    private ModDiscs() {
    }

    public static final List<Item> DISCS = new ArrayList<>();

    public static void init() {
        for (String id : readList()) {
            String n = id.substring("music_disc_".length());
            SoundEvent snd = SoundEvent.createVariableRangeEvent(BplaThreat.id("music.disc_" + n));
            Registry.register(BuiltInRegistries.SOUND_EVENT, BplaThreat.id("music.disc_" + n), snd);
            ResourceKey<Item> key = ResourceKey.create(Registries.ITEM, BplaThreat.id(id));
            ResourceKey<net.minecraft.world.item.JukeboxSong> song = ResourceKey.create(Registries.JUKEBOX_SONG, BplaThreat.id("disc_" + n));
            Item item = Registry.register(BuiltInRegistries.ITEM, key,
                    new Item(new Item.Properties().setId(key).stacksTo(1).rarity(Rarity.RARE).jukeboxPlayable(song)));
            DISCS.add(item);
            checkFile(n);
        }
        BplaThreat.LOG.info("BPLA Threat: пластинок {}", DISCS.size());
    }

    /**
     * Подсказки в лог, если музыку пластинки заменили вручную: стерео (в проигрывателе будет слышно на весь мир
     * одинаково) или длина в jukebox_song/disc_N.json не совпадает с файлом (проигрыватель оборвёт песню раньше).
     */
    private static void checkFile(String n) {
        com.bpla.threat.concert.OggInfo info = com.bpla.threat.concert.OggInfo.read("/assets/bpla_threat/sounds/music/disc_" + n + ".ogg");
        if (info == null) {
            BplaThreat.LOG.warn("Пластинка {}: нет файла sounds/music/disc_{}.ogg или это не Ogg Vorbis", n, n);
            return;
        }
        if (info.channels() != 1)
            BplaThreat.LOG.warn("Пластинка {}: файл стерео ({} канала) — сохрани трек в моно, иначе звук не будет идти от проигрывателя", n, info.channels());
        try (InputStream in = ModDiscs.class.getResourceAsStream("/data/bpla_threat/jukebox_song/disc_" + n + ".json")) {
            if (in == null) return;
            double len = com.google.gson.JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8))
                    .getAsJsonObject().get("length_in_seconds").getAsDouble();
            if (info.seconds() > 1 && info.seconds() > len + 2)
                BplaThreat.LOG.warn("Пластинка {}: файл {} с, а в jukebox_song/disc_{}.json length_in_seconds = {} — проигрыватель оборвёт песню. Поправь число.",
                        n, String.format("%.1f", info.seconds()), n, len);
        } catch (Exception ignored) {
        }
    }

    private static List<String> readList() {
        try (InputStream in = ModDiscs.class.getResourceAsStream("/assets/bpla_threat/discs.txt")) {
            if (in == null) return Collections.emptyList();
            List<String> out = new ArrayList<>();
            try (BufferedReader r = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8))) {
                String line;
                while ((line = r.readLine()) != null) if (line.startsWith("music_disc_")) out.add(line.trim());
            }
            return out;
        } catch (Exception e) {
            BplaThreat.LOG.warn("discs.txt: " + e);
            return Collections.emptyList();
        }
    }

    public static ItemStack random() {
        if (DISCS.isEmpty()) return ItemStack.EMPTY;
        return new ItemStack(DISCS.get(ThreadLocalRandom.current().nextInt(DISCS.size())));
    }

    /** С шансом выронить случайную пластинку в точке (на землю под ней). */
    public static boolean maybeDrop(ServerLevel level, Vec3 pos, double chance) {
        if (DISCS.isEmpty() || ThreadLocalRandom.current().nextDouble() >= chance) return false;
        int y = level.getHeight(net.minecraft.world.level.levelgen.Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, (int) Math.floor(pos.x), (int) Math.floor(pos.z));
        double dy = Math.min(pos.y, y + 1.0);
        ItemEntity e = new ItemEntity(level, pos.x, dy, pos.z, random());
        e.setGlowingTag(true);                       // чтобы найти в траве
        e.setUnlimitedLifetime();
        level.addFreshEntity(e);
        BplaThreat.LOG.info("[DISC] выпала пластинка у {}", e.blockPosition());
        return true;
    }

    public static boolean isDisc(ItemStack s) {
        return DISCS.contains(s.getItem());
    }

    /** «Діджей Майдану»: собрать все пластинки (проверка инвентаря раз в 5 сек.). */
    public static void tick(net.minecraft.server.MinecraftServer server) {
        if (DISCS.isEmpty() || server.getTickCount() % 100 != 37) return;
        for (net.minecraft.server.level.ServerPlayer p : server.getPlayerList().getPlayers()) {
            var inv = p.getInventory();
            List<String> have = null;
            for (int i = 0; i < inv.getContainerSize(); i++) {
                ItemStack s = inv.getItem(i);
                if (!isDisc(s)) continue;
                String id = BuiltInRegistries.ITEM.getKey(s.getItem()).toString();
                if (have == null) have = BplaStats.player(p).discs;
                if (!have.contains(id)) {
                    have.add(id);
                    BplaStats.markDirty();
                }
            }
            if (have != null && have.size() >= DISCS.size()) Achievements.award(p, "dj");
        }
    }
}
