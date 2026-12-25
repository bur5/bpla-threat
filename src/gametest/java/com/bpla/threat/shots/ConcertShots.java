package com.bpla.threat.shots;

import com.bpla.threat.BplaConfig;
import com.bpla.threat.BplaStats;
import com.bpla.threat.concert.Concert;
import com.bpla.threat.entity.PerformerEntity;
import com.bpla.threat.shelter.Shelter;
import com.bpla.threat.shelter.ShelterEvacuation;
import com.bpla.threat.shelter.ShelterKind;
import com.bpla.threat.shelter.VillageShelters;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

import java.util.Locale;

/**
 * Концерт в настоящей деревне: сет-лист, опоздавший слушатель, тревога посреди номера, дива уводит всех в убежище,
 * допевает там, отбой и финал. Заодно — смена сложности командой.
 */
@SuppressWarnings("UnstableApiUsage")
final class ConcertShots {
    private ConcertShots() {
    }

    private static String status(TestSingleplayerContext sp) {
        return sp.getServer().computeOnServer(s -> Concert.status());
    }

    private static boolean waitStatus(ClientGameTestContext ctx, TestSingleplayerContext sp, String what, int ticks) {
        for (int i = 0; i < ticks / 10; i++) {
            if (status(sp).contains(what)) return true;
            ctx.waitTicks(10);
        }
        System.out.println("[shots] concert: no «" + what + "» after " + ticks + " ticks, status " + status(sp));
        return false;
    }

    private static void camera(ClientGameTestContext ctx, TestSingleplayerContext sp, Vec3 eye, Vec3 to, int wait) {
        Vec3 d = to.subtract(eye);
        double yaw = Math.toDegrees(Math.atan2(-d.x, d.z)), pitch = -Math.toDegrees(Math.atan2(d.y, Math.hypot(d.x, d.z)));
        sp.getServer().runCommand(String.format(Locale.ROOT, "tp @a %.2f %.2f %.2f %.1f %.1f", eye.x, eye.y - 1.62, eye.z, yaw, pitch));
        ctx.waitTicks(wait);
        MaidanShots.waitRender(sp);
        ctx.waitTicks(4);
    }

    private static int top(ServerLevel l, int x, int z) {
        return l.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z);
    }

    /** Самая ровная площадка рядом с колоколом: {x, y, z, dx, dz} — сцена и куда смотрит публика. */
    private static double[] flat(ServerLevel l, BlockPos c) {
        double best = 1e9;
        double[] out = null;
        for (int dx = -40; dx <= 40; dx += 2)
            for (int dz = -40; dz <= 40; dz += 2)
                for (int[] dir : new int[][]{{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) {
                    int x = c.getX() + dx, z = c.getZ() + dz, y = top(l, x, z);
                    double bad = Math.hypot(dx, dz) * 0.4;
                    for (int a = -3; a <= 14; a++)
                        for (int b = -5; b <= 5; b++) {
                            int px = x + dir[0] * a + dir[1] * b, pz = z + dir[1] * a + dir[0] * b, py = top(l, px, pz);
                            bad += Math.min(6, Math.abs(py - y));
                            BlockPos under = new BlockPos(px, py - 1, pz);
                            if (!l.getFluidState(under).isEmpty() || l.getBlockState(under).is(net.minecraft.tags.BlockTags.ICE)) bad += 4;
                        }
                    if (bad < best) {
                        best = bad;
                        out = new double[]{x + 0.5, y, z + 0.5, dir[0], dir[1]};
                    }
                }
        System.out.println("[shots] concert place " + java.util.Arrays.toString(out) + " roughness " + best);
        return out;
    }

    private static Vec3 diva(TestSingleplayerContext sp, Vec3 near) {
        return sp.getServer().computeOnServer(s -> {
            for (var e : s.overworld().getEntitiesOfClass(PerformerEntity.class, new AABB(near, near).inflate(90, 40, 90), e -> e.role() == PerformerEntity.DIVA))
                return e.position();
            return near;
        });
    }

    static void run(ClientGameTestContext context) {
        BplaConfig before = BplaConfig.get().copy();
        net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldSave save = null;
        try (TestSingleplayerContext sp = context.worldBuilder().setUseConsistentSettings(false)
                .adjustSettings(s -> {
                    s.setSeed("bpla-shelters");
                    s.setAllowCommands(true);
                }).create()) {
            var server = sp.getServer();
            server.runCommand("gamemode spectator @a");
            server.runCommand("time set 5000");
            server.runCommand("weather clear");
            server.runOnServer(s -> {
                BplaConfig c = BplaConfig.get();
                c.debug = true;
                c.randomEnabled = c.ballisticRandom = c.tccEnabled = false;
                c.villageShelterChance = c.villageShelterBigChance = 1;
                c.concertSongsMin = c.concertSongsMax = 2;
                c.concertEncoreAudience = 5;
                c.alertMinSeconds = 80;                                      // тревога дольше, чем спуск в убежище
            });
            // --- сложность командой: уже назначенная большая атака сдвигается, значения видны в чате
            server.runOnServer(s -> {
                long t = s.overworld().getGameTime();
                BplaStats.global().nextSmallWave = t + 48000;
                BplaStats.global().nextBigAttack = t + 240000;
            });
            context.waitTicks(160);
            context.runOnClient(c -> c.player.connection.sendCommand("bpla difficulty hard"));      // как набрал бы игрок: ответ — в чат
            context.waitTicks(10);
            context.takeScreenshot("difficulty_chat");
            long[] next = server.computeOnServer(s -> new long[]{BplaStats.global().nextSmallWave - s.overworld().getGameTime(), BplaStats.global().nextBigAttack - s.overworld().getGameTime()});
            System.out.println("[shots] DIFFICULTY hard: small wave in " + next[0] + " (was 48000), big attack in " + next[1] + " (was 240000) "
                    + (next[0] < 26000 && next[1] < 121000 && next[1] > 100000 ? "DIFFICULTY_RESCALE_OK" : "DIFFICULTY_RESCALE_FAIL"));
            server.runCommand("bpla difficulty normal");
            server.runCommand("gamerule send_command_feedback false");          // дальше в кадре не нужны ответы на команды съёмки

            BlockPos v = new BlockPos(-457, 60, -5);
            server.runCommand(String.format(Locale.ROOT, "tp @a %d %d %d 0 60", v.getX(), v.getY() + 45, v.getZ()));
            for (int i = 0, same = 0, last = -1; i < 60 && same < 6; i++) {
                context.waitTicks(20);
                int n = server.computeOnServer(s -> VillageShelters.all().size());
                same = n > 0 && n == last ? same + 1 : 0;
                last = n;
            }
            Shelter big = server.computeOnServer(s -> VillageShelters.all().stream().filter(x -> x.kind == ShelterKind.BIG).findFirst().orElse(null));
            System.out.println("[shots] concert: shelters " + server.computeOnServer(s -> VillageShelters.all().toString()));
            double[] f = server.computeOnServer(s -> flat(s.overworld(), v));
            Vec3 stage = new Vec3(f[0], f[1], f[2]), dir = new Vec3(f[3], 0, f[4]), side = new Vec3(-dir.z, 0, dir.x);

            // деревня маленькая и рассыпана по склонам — добавим у сцены ещё жителей
            for (int i = 0; i < 10; i++) {
                Vec3 p = stage.add(dir.scale(7 + i % 3 * 2)).add(side.scale(i % 5 * 2 - 4));
                server.runCommand(String.format(Locale.ROOT, "execute positioned %.1f %.1f %.1f positioned over motion_blocking_no_leaves run summon minecraft:villager ~ ~ ~", p.x, p.y, p.z));
            }

            // --- номер 1: игрок далеко, музыки не слышит; подошёл посреди номера
            server.runCommand(String.format(Locale.ROOT, "tp @a %.1f %.1f %.1f", stage.x + 150, stage.y + 40, stage.z));
            context.waitTicks(20);
            System.out.println("[shots] concert start " + server.computeOnServer(s -> Concert.start(s.overworld(), stage, false, "command", stage.add(dir.scale(8)))));
            waitStatus(context, sp, "SHOW", 400);
            context.waitTicks(100);
            MaidanShots.pressF1(context);                                    // полоса концерта и надпись над хотбаром видны
            camera(context, sp, stage.add(dir.scale(15)).add(side.scale(5)).add(0, 7, 0), stage.add(dir.scale(3)), 240);
            context.takeScreenshot("concert_set_1");
            System.out.println("[shots] " + status(sp));
            server.runCommand("bpla concert next");
            context.waitTicks(60);
            context.takeScreenshot("concert_set_break");
            waitStatus(context, sp, "SHOW", 300);
            context.waitTicks(200);
            camera(context, sp, stage.add(dir.scale(6)).add(side.scale(-3.5)).add(0, 2.6, 0), stage.add(0, 1.2, 0), 40);
            context.takeScreenshot("concert_set_2");
            server.runCommand("bpla perf concert_village");
            System.out.println("[shots] " + status(sp));

            // --- тревога посреди второго номера
            camera(context, sp, stage.add(dir.scale(15)).add(side.scale(5)).add(0, 7, 0), stage.add(dir.scale(3)), 5);
            server.runCommand("bpla start small");
            context.waitTicks(45);
            context.takeScreenshot("concert_alarm");
            context.waitTicks(20);
            Vec3 star = diva(sp, stage);                                      // дива впереди, за ней публика
            camera(context, sp, star.add(side.scale(7)).add(dir.scale(3)).add(0, 5, 0), star.add(0, 1, 0), 2);
            context.waitTicks(40);
            context.takeScreenshot("concert_alarm2");
            System.out.println("[shots] " + status(sp));
            if (big != null) {
                BlockPos e = big.entrance;
                Vec3 door = Vec3.atBottomCenterOf(e), in = Vec3.atBottomCenterOf(big.landing).subtract(door).multiply(1, 0, 1).normalize();
                Vec3 across = new Vec3(-in.z, 0, in.x);
                camera(context, sp, door.subtract(in.scale(9)).add(across.scale(6)).add(0, 6, 0), door.add(0, 1, 0), 10);
                for (int i = 0; i < 24; i++) {                              // ждём, пока дива подойдёт ко входу
                    if (diva(sp, stage).distanceTo(door) < 7 || !status(sp).contains("EVACUATE")) break;
                    context.waitTicks(10);
                }
                context.takeScreenshot("concert_to_shelter");
                context.waitTicks(60);
                context.takeScreenshot("concert_to_shelter2");
            }
            waitStatus(context, sp, "SHOW", 1400);
            System.out.println("[shots] " + status(sp) + "; guests/inside/stairs " + server.computeOnServer(s -> java.util.Arrays.toString(ShelterEvacuation.counts())));
            if (big != null) {
                context.waitTicks(120);
                inHall(context, sp, big, "concert_shelter_1", new double[]{12.4, 2.7, 9.5}, new double[]{5.5, 0.9, 8.6});
                context.waitTicks(160);
                inHall(context, sp, big, "concert_shelter_2", new double[]{8.6, 2.6, 6.3}, new double[]{4.9, 0.9, 8.9});
                inHall(context, sp, big, "concert_shelter_3", new double[]{4.4, 2.7, 6.3}, new double[]{9.5, 0.4, 9.6});
                server.runCommand("bpla perf concert_shelter");
            }
            waitStatus(context, sp, "FINALE", 4500);                      // с бисом, если зрителей хватило
            context.waitTicks(20);
            if (big != null) inHall(context, sp, big, "concert_shelter_finale", new double[]{12.4, 2.7, 9.5}, new double[]{5.5, 0.9, 8.6});
            System.out.println("[shots] " + status(sp) + ", alarm " + server.computeOnServer(s -> com.bpla.threat.ShelterManager.anyAlert()));
            for (int i = 0; i < 100 && server.computeOnServer(s -> Concert.active()); i++) context.waitTicks(20);
            context.waitTicks(500);
            System.out.println("[shots] CONCERT_AFTER active " + server.computeOnServer(s -> Concert.active()) + ", performers left "
                    + server.computeOnServer(s -> s.overworld().getEntitiesOfClass(PerformerEntity.class, new AABB(stage, stage).inflate(120, 60, 120), x -> true).size())
                    + ", guests/inside/stairs " + server.computeOnServer(s -> java.util.Arrays.toString(ShelterEvacuation.counts())));
            MaidanShots.pressF1(context);

            // --- игрок вышел посреди концерта и зашёл снова: ни артистов, ни концерта
            server.runOnServer(s -> Concert.start(s.overworld(), stage, false, "command", stage.add(dir.scale(8))));
            waitStatus(context, sp, "SHOW", 400);
            context.waitTicks(60);
            save = sp.getWorldSave();
        } catch (Throwable t) {
            System.out.println("[shots] concert failed " + t);
            t.printStackTrace(System.out);
        }
        if (save != null) try (TestSingleplayerContext again = save.open()) {
            context.waitTicks(100);
            int left = again.getServer().computeOnServer(s -> {
                int n = 0;
                for (var e : s.overworld().getAllEntities()) if (e instanceof PerformerEntity) n++;
                return n;
            });
            boolean active = again.getServer().computeOnServer(s -> Concert.active());
            System.out.println("[shots] after leaving mid-show and joining again: performers " + left + ", active " + active + " "
                    + (left == 0 && !active ? "CONCERT_REJOIN_OK" : "CONCERT_REJOIN_FAIL"));
        } catch (Throwable t) {
            System.out.println("[shots] rejoin failed " + t);
            t.printStackTrace(System.out);
        }
        BplaConfig.replace(before);
    }

    /** Кадр в зале: координаты чертежа (tools/gen_shelters.py), высота — от пола. */
    private static void inHall(ClientGameTestContext ctx, TestSingleplayerContext sp, Shelter s, String name, double[] eye, double[] to) {
        camera(ctx, sp, hall(s, eye), hall(s, to), 12);
        ctx.takeScreenshot(name);
    }

    private static Vec3 hall(Shelter s, double[] p) {
        double x = p[0], y = s.landing.getY() + p[1], z = p[2] + 2;
        int w = s.blueprint().w, d = s.blueprint().d;
        double[] o = switch (s.rot) {
            case NONE -> new double[]{x, z};
            case CLOCKWISE_90 -> new double[]{d - z, x};
            case CLOCKWISE_180 -> new double[]{w - x, d - z};
            case COUNTERCLOCKWISE_90 -> new double[]{z, w - x};
        };
        return new Vec3(s.origin.getX() + o[0], y, s.origin.getZ() + o[1]);
    }
}
