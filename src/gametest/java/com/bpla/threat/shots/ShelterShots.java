package com.bpla.threat.shots;

import com.bpla.threat.BplaConfig;
import com.bpla.threat.shelter.Shelter;
import com.bpla.threat.shelter.ShelterEvacuation;
import com.bpla.threat.shelter.ShelterKind;
import com.bpla.threat.shelter.VillageShelters;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.entity.SignBlockEntity;
import net.minecraft.world.level.levelgen.Heightmap;

import java.util.Locale;

/**
 * Укрытия в настоящей сгенерированной деревне: игрок прилетает, мод сам ставит убежище и погреба;
 * кадры снаружи и внутри, затем тревога — стрелка над хотбаром и жители внизу.
 */
@SuppressWarnings("UnstableApiUsage")
final class ShelterShots {
    private ShelterShots() {
    }

    /** Кадр в координатах чертежа (tools/gen_shelters.py): откуда и куда смотрим; off — сдвиг начала координат чертежа. */
    private static void shot(ClientGameTestContext ctx, TestSingleplayerContext sp, String name, Shelter s, double[] eye, double[] to, int wait) {
        double[] a = world(s, eye), b = world(s, to);
        double dx = b[0] - a[0], dy = b[1] - a[1], dz = b[2] - a[2];
        double yaw = Math.toDegrees(Math.atan2(-dx, dz)), pitch = -Math.toDegrees(Math.atan2(dy, Math.hypot(dx, dz)));
        sp.getServer().runCommand(String.format(Locale.ROOT, "tp @a %.2f %.2f %.2f %.1f %.1f", a[0], a[1] - 1.62, a[2], yaw, pitch));
        ctx.waitTicks(wait);
        MaidanShots.waitRender(sp);
        ctx.waitTicks(6);
        ctx.runOnClient(MaidanShots::clearChat);
        ctx.takeScreenshot(name);
    }

    private static double[] world(Shelter s, double[] p) {
        boolean big = s.kind == ShelterKind.BIG;
        double x = p[0] + (big ? 0 : 1), y = p[1] + s.blueprint().ground, z = p[2] + 2;
        int w = s.blueprint().w, d = s.blueprint().d;
        double[] o = switch (s.rot) {
            case NONE -> new double[]{x, z};
            case CLOCKWISE_90 -> new double[]{d - z, x};
            case CLOCKWISE_180 -> new double[]{w - x, d - z};
            case COUNTERCLOCKWISE_90 -> new double[]{z, w - x};
        };
        return new double[]{s.origin.getX() + o[0], s.origin.getY() + y, s.origin.getZ() + o[1]};
    }

    /** Прилететь к деревне и подождать, пока мод построит укрытия. */
    private static void visit(ClientGameTestContext context, TestSingleplayerContext sp, BlockPos v) {
        var server = sp.getServer();
        int had = server.computeOnServer(s -> VillageShelters.all().size());
        server.runCommand(String.format(Locale.ROOT, "tp @a %d %d %d 0 60", v.getX(), v.getY() + 45, v.getZ()));
        int last = -1, same = 0;
        for (int i = 0; i < 60 && same < 8; i++) {
            context.waitTicks(20);
            int n = server.computeOnServer(s -> VillageShelters.all().size());
            same = n > had && n == last ? same + 1 : 0;
            last = n;
        }
        System.out.println("[shots] village " + v.toShortString() + ": " + (last - had) + " shelters");
    }

    static void run(ClientGameTestContext context) {
        try (TestSingleplayerContext sp = context.worldBuilder().setUseConsistentSettings(false)
                .adjustSettings(s -> s.setSeed("bpla-shelters")).create()) {
            var server = sp.getServer();
            server.runCommand("gamemode spectator @a");
            server.runCommand("time set noon");
            server.runCommand("weather clear");
            server.runOnServer(s -> {
                BplaConfig c = BplaConfig.get();
                c.debug = true;
                c.randomEnabled = c.ballisticRandom = c.tccEnabled = false;
                c.villageShelterChance = c.villageShelterBigChance = 1;
                c.villageCellarsMax = 3;
            });
            // деревни этого мира: снежная (16 жителей), равнинная, саванна — мод должен сам их заметить и построить укрытия
            BlockPos v = new BlockPos(-457, 60, -5);
            visit(context, sp, v);
            System.out.println("[shots] shelters built by itself: " + server.computeOnServer(s -> VillageShelters.all().toString()));
            Shelter big = server.computeOnServer(s -> VillageShelters.all().stream().filter(x -> x.kind == ShelterKind.BIG).findFirst().orElse(null));
            Shelter cel = server.computeOnServer(s -> VillageShelters.all().stream().filter(x -> x.kind == ShelterKind.CELLAR).findFirst().orElse(null));
            context.waitTicks(60);
            if (big != null) {
                shot(context, sp, "shelter_village", big, new double[]{-16, 17, -20}, new double[]{4, 0, 4}, 80);
                shot(context, sp, "shelter_big_out", big, new double[]{-4.5, 4.2, -7}, new double[]{2.5, .6, 3}, 30);
                shot(context, sp, "shelter_big_front", big, new double[]{2, 1.8, -6}, new double[]{2, 1.0, 3}, 20);
                shot(context, sp, "shelter_big_stairs", big, new double[]{2, 1.5, -1.4}, new double[]{2, -4, 8}, 20);
                shot(context, sp, "shelter_big_hall", big, new double[]{4.6, -7.1, 6.4}, new double[]{12, -8.6, 10.6}, 20);
                shot(context, sp, "shelter_big_hall2", big, new double[]{12.4, -7.2, 12.6}, new double[]{6, -8.4, 6.5}, 20);
                shot(context, sp, "shelter_big_med", big, new double[]{5.5, -7.4, 6.6}, new double[]{5.4, -8.5, 2.5}, 20);
                shot(context, sp, "shelter_big_tech", big, new double[]{9.5, -7.4, 6.6}, new double[]{9.4, -8.5, 2.5}, 20);
                shot(context, sp, "shelter_big_kids", big, new double[]{13.5, -7.4, 6.6}, new double[]{13.4, -8.6, 2.5}, 20);
            }
            if (cel != null) {
                shot(context, sp, "shelter_cellar_out", cel, new double[]{1.2, 1.9, -5.2}, new double[]{2.5, 1.2, 1}, 60);
                shot(context, sp, "shelter_cellar_out2", cel, new double[]{9.5, 4.5, -3}, new double[]{2, 0, 5}, 20);
                shot(context, sp, "shelter_cellar_wide", cel, new double[]{-10, 9, -13}, new double[]{2.5, 0, 5}, 30);
                shot(context, sp, "shelter_cellar_in", cel, new double[]{2.5, -3.3, 7.05}, new double[]{2.5, -4.4, 10.5}, 20);
                shot(context, sp, "shelter_cellar_in2", cel, new double[]{4.2, -3.4, 10.6}, new double[]{0.6, -4.5, 7.8}, 20);
            }
            // другие биомы: только снаружи
            for (BlockPos o : new BlockPos[]{new BlockPos(20, 114, -718), new BlockPos(1396, 79, -171)}) {
                int had = server.computeOnServer(s -> VillageShelters.all().size());
                visit(context, sp, o);
                for (Shelter x : server.computeOnServer(s -> java.util.List.copyOf(VillageShelters.all())).subList(had, server.computeOnServer(s -> VillageShelters.all().size()))) {
                    String n = "shelter_" + x.wood + "_" + x.kind.file;
                    if (x.kind == ShelterKind.BIG) shot(context, sp, n, x, new double[]{0, 2.6, -7}, new double[]{2, 1, 1}, 80);
                    else shot(context, sp, n, x, new double[]{1, 2.4, -6.5}, new double[]{2.5, 1, 2}, 40);
                }
            }
            server.runCommand("tp @a -457 90 -5 0 60");
            context.waitTicks(200);
            // указатель у колокола
            BlockPos sign = server.computeOnServer(s -> {
                for (int cx = (v.getX() >> 4) - 5; cx <= (v.getX() >> 4) + 5; cx++)
                    for (int cz = (v.getZ() >> 4) - 5; cz <= (v.getZ() >> 4) + 5; cz++)
                        for (var be : s.overworld().getChunk(cx, cz).getBlockEntities().values())
                            if (be instanceof SignBlockEntity sg) {
                                String t = "";
                                for (var slot : net.minecraft.world.level.block.entity.SignTextSlot.values())
                                    for (var m : sg.getText(slot).getMessages(false)) t += m.getString();
                                if (t.contains("➡")) return be.getBlockPos();
                            }
                return null;
            });
            System.out.println("[shots] pointer sign " + sign);
            if (sign != null) {
                float yaw = server.computeOnServer(s -> {
                    var st = s.overworld().getBlockState(sign);
                    return st.getValue(net.minecraft.world.level.block.StandingSignBlock.ROTATION) * 22.5f;
                });
                double nx = -Math.sin(Math.toRadians(yaw)), nz = Math.cos(Math.toRadians(yaw));
                server.runCommand(String.format(Locale.ROOT, "tp @a %.2f %.2f %.2f %.1f 12", sign.getX() + .5 + nx * 3, sign.getY() + .1, sign.getZ() + .5 + nz * 3, yaw + 180));
                context.waitTicks(40);
                MaidanShots.waitRender(sp);
                context.runOnClient(MaidanShots::clearChat);
                context.takeScreenshot("shelter_pointer");
            }
            // тревога: игрок на площади, стрелка над хотбаром; жители бегут вниз
            Shelter main = big != null ? big : cel;
            if (main == null) return;
            BlockPos e = main.entrance;
            int[] spot = server.computeOnServer(s -> {                    // сухое ровное место в 10–16 блоках от входа
                for (int r = 12; r <= 20; r += 2)
                    for (int k = 0; k < 24; k++) {
                        int x = e.getX() + (int) (Math.cos(k * .2618) * r), z = e.getZ() + (int) (Math.sin(k * .2618) * r);
                        int y = s.overworld().getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z);
                        var g = s.overworld().getBlockState(new BlockPos(x, y - 1, z));
                        if (Math.abs(y - e.getY()) <= 2 && g.getFluidState().isEmpty() && s.overworld().canSeeSky(new BlockPos(x, y + 1, z))) return new int[]{x, y, z};
                    }
                return new int[]{e.getX(), e.getY(), e.getZ()};
            });
            int gx = spot[0], gy = spot[1], gz = spot[2];
            server.runCommand("gamemode creative @a");
            double yaw = Math.toDegrees(Math.atan2(-(e.getX() - gx), e.getZ() - gz));
            server.runCommand(String.format(Locale.ROOT, "tp @a %d %d %d %.1f 8", gx, gy, gz, yaw));
            context.waitTicks(20);
            server.runCommand("bpla start small");
            context.waitTicks(300);                                       // сообщения чата успевают погаснуть
            System.out.println("[shots] arrow target " + server.computeOnServer(s -> com.bpla.threat.ShelterManager.nearestShelter(s.overworld(),
                    s.getPlayerList().getPlayers().get(0).position(), 128)) + " entrance " + e);
            context.takeScreenshot("shelter_alert_a");
            MaidanShots.pressF1(context);
            context.waitTicks(10);
            context.takeScreenshot("shelter_alert_b");
            context.waitTicks(400);
            server.runOnServer(s -> ShelterEvacuation.dump());
            System.out.println("[shots] SHELTER_ALERT guests/inside/stairs " + server.computeOnServer(s -> java.util.Arrays.toString(ShelterEvacuation.counts())));
            // игрок спускается сам: «✔ в укрытии»
            server.runCommand(String.format(Locale.ROOT, "tp @a %d %d %d", main.landing.getX(), main.landing.getY(), main.landing.getZ()));
            context.waitTicks(30);
            System.out.println("[shots] player inside: " + server.computeOnServer(s -> VillageShelters.inside(s.getPlayerList().getPlayers().get(0))));
            context.takeScreenshot("shelter_inside_hud");
            MaidanShots.pressF1(context);
            server.runCommand("gamemode spectator @a");
            if (big != null) {
                shot(context, sp, "shelter_big_people", big, new double[]{4.6, -7.1, 6.4}, new double[]{12, -8.6, 10.6}, 20);
                shot(context, sp, "shelter_big_people2", big, new double[]{12.4, -7.2, 12.6}, new double[]{6, -8.4, 6.5}, 20);
            }
            for (Shelter c : server.computeOnServer(s -> java.util.List.copyOf(VillageShelters.all())))
                if (c.kind == ShelterKind.CELLAR && server.computeOnServer(s -> !s.overworld().getEntitiesOfClass(net.minecraft.world.entity.npc.villager.Villager.class,
                        new net.minecraft.world.phys.AABB(c.landing).inflate(6, 2, 6), VillageShelters::inside).isEmpty())) {
                    shot(context, sp, "shelter_cellar_people", c, new double[]{2.5, -3.3, 7.05}, new double[]{2.5, -4.4, 10.5}, 40);
                    break;
                }
            server.runCommand("bpla perf shelter_alert");
            server.runCommand("bpla stop");
            context.waitTicks(500);
            System.out.println("[shots] SHELTER_AFTER guests/inside/stairs " + server.computeOnServer(s -> java.util.Arrays.toString(ShelterEvacuation.counts())));
            int left = server.computeOnServer(s -> s.overworld().getEntitiesOfClass(net.minecraft.world.entity.npc.villager.Villager.class,
                    new net.minecraft.world.phys.AABB(main.entrance).inflate(100, 40, 100), VillageShelters::inside).size());
            System.out.println("[shots] SHELTER_AFTER villagers still inside " + left);
        } catch (Throwable t) {
            System.out.println("[shots] shelters failed " + t);
            t.printStackTrace(System.out);
        }
    }
}
