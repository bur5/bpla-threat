#!/usr/bin/env python3
"""Робот-игрок, сервер для друзей: настоящий отдельный сервер и два настоящих клиента (RobotA — хозяин с правами OP, RobotB — друг).

Сценарии: концерт и опоздавший слушатель, тревога посреди концерта, вещи игрока, вышедшего из учебки, падение сервера (kill -9),
а с ключом --load — ещё 10 минут под нагрузкой с замером TPS и памяти. Итог — robot_out/duo_checks.txt, строки CHECK имя OK|FAIL.
"""
import collections
import json
import os
import pathlib
import re
import signal
import socket
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "robot_out"
OUT.mkdir(exist_ok=True)
LOAD = "--load" in sys.argv
LOAD_SECONDS = 600
VX, VZ = -457, -5                      # снежная деревня в мире bpla-shelters
SX, SZ = -503, -31                     # ровное место на её краю: здесь стоит RobotA, сцена — в 7 блоках к востоку от него
failed, total = [], 0
servers = []


def say(s):
    print(time.strftime("[%H:%M:%S] ") + s, flush=True)


def check(name, ok, details=""):
    global total
    total += 1
    line = f"CHECK {name} {'OK' if ok else 'FAIL'} {details}"
    if not ok:
        failed.append(name)
    say(line)
    with open(OUT / "duo_checks.txt", "a", encoding="utf-8") as f:
        f.write(line + "\n")
    return ok


def part(name, body):
    t = time.time()
    say(f"=== {name}")
    try:
        body()
    except Exception as e:                       # сорвавшийся сценарий — проваленная проверка, остальные идут дальше
        import traceback
        traceback.print_exc()
        check(name, False, f"сценарий оборвался: {e!r}")
    say(f"=== {name}: {time.time() - t:.0f} с")


class Server:
    def __init__(self):
        servers.append(self)
        self.path = OUT / f"server{len(servers)}.log"
        self.file = open(self.path, "wb")
        self.proc = subprocess.Popen(["./gradlew", "-ProbotServer", "runServer", "--console=plain"], cwd=ROOT, stdin=subprocess.PIPE,
                                     stdout=self.file, stderr=subprocess.STDOUT)
        if not self.wait(r"Done \(", 300):
            raise RuntimeError("сервер не запустился, см. " + self.path.name)
        self.pid = next(int(p.name) for p in pathlib.Path("/proc").iterdir() if p.name.isdigit() and self.is_game(p))

    @staticmethod
    def is_game(p):
        try:
            return os.readlink(p / "cwd") == str(ROOT / "run") and os.path.basename(os.readlink(p / "exe")).startswith("java")
        except OSError:
            return False

    def text(self, since=0):
        data = self.path.read_bytes()[since:].decode("utf-8", "replace")
        return data

    def mark(self):
        return self.path.stat().st_size

    def send(self, cmd):
        self.proc.stdin.write((cmd + "\n").encode())
        self.proc.stdin.flush()

    def wait(self, rx, timeout, since=0):
        end = time.time() + timeout
        while time.time() < end:
            m = re.search(rx, self.text(since))
            if m:
                return m
            if self.proc.poll() is not None:
                break
            time.sleep(0.3)
        return None

    def ask(self, cmd, rx, timeout=8):
        at = self.mark()
        self.send(cmd)
        return self.wait(rx, timeout, at)

    def kill(self):
        os.kill(self.pid, signal.SIGKILL)
        self.proc.wait(60)
        say("сервер убит (kill -9)")

    def stop(self):
        self.send("stop")
        self.proc.wait(90)


class Bot:
    def __init__(self, who, port, display):
        self.who, self.name = who, "Robot" + who.upper()
        self.dir = ROOT / "build/run" / f"robot_{who}"
        env = dict(os.environ, LP_NUM_THREADS="2")
        self.log = OUT / f"client_{who}.log"
        self.proc = subprocess.Popen(
            ["nice", "-n", "5", "xvfb-run", "-n", str(display), "-s", "-screen 0 1600x900x24 +extension GLX +render -noreset", "./gradlew", "-Pshots",
             "-PshotsMode=robot_client", f"-Probot={who}", f"-ProbotName={self.name}", f"-ProbotPort={port}", "runClientGameTest", "--console=plain"],
            cwd=ROOT, stdout=open(self.log, "wb"), stderr=subprocess.STDOUT, env=env)
        self.port = port

    def ready(self):
        end = time.time() + 240
        while time.time() < end:
            if self.proc.poll() is not None:
                raise RuntimeError(f"клиент {self.name} закрылся")
            if "[robot] READY" in self.log.read_text(encoding="utf-8", errors="replace"):
                self.sock = socket.create_connection(("127.0.0.1", self.port))
                self.io = self.sock.makefile("rw", encoding="utf-8", newline="\n")
                return
            time.sleep(1)
        raise RuntimeError(f"клиент {self.name} не запустился")

    def do(self, line, timeout=120):
        self.sock.settimeout(timeout)
        self.io.write(line + "\n")
        self.io.flush()
        r = self.io.readline().rstrip("\n")
        if not r.startswith("OK"):
            raise RuntimeError(f"{self.name}: {line} → {r}")
        return r[3:]

    def join(self):
        """Войти на сервер. Сразу после запуска он может оборвать первую попытку — игрок просто жмёт ещё раз."""
        for left in (2, 1, 0):
            try:
                return self.do("connect " + ADDR)
            except RuntimeError as e:
                if not left:
                    raise
                say(f"{e} — ещё раз")
                self.do("disconnect")
                time.sleep(3)

    def state(self):
        return json.loads(self.do("state"))

    def events(self, since, kind=None, part=""):
        """Что пришло клиенту от сервера после момента since (секунды)."""
        f, out = self.dir / "robot_events.tsv", []
        if f.exists():
            for line in f.read_text(encoding="utf-8").splitlines():
                p = line.split("\t", 2)
                if len(p) == 3 and int(p[0]) >= since * 1000 and (kind is None or p[1] == kind) and part in p[2]:
                    out.append((int(p[0]) / 1000, p[1], p[2]))
        return out

    def hear(self, since, kind, part, timeout):
        end = time.time() + timeout
        while time.time() < end:
            e = self.events(since, kind, part)
            if e:
                return e[0]
            time.sleep(0.3)
        return None

    def until(self, test, timeout):
        """Ждать, пока состояние игрока не станет нужным; возвращает последнее."""
        end = time.time() + timeout
        s = self.state()
        while not test(s) and time.time() < end:
            time.sleep(1)
            s = self.state()
        return s


def sound(e):
    """SOUND: название источник x y z громкость."""
    p = e[2].split(" ")
    return p[0], tuple(float(v) for v in p[2:5]), float(p[5])


def near(a, b, r):
    return sum((x - y) ** 2 for x, y in zip(a, b)) <= r * r


def put(srv, name, x, z, yaw=180, pitch=5):
    srv.send(f"execute positioned {x} 64 {z} positioned over motion_blocking_no_leaves run tp {name} ~ ~ ~ {yaw} {pitch}")


def film(srv, bot, name, eye, to):
    """Снимок со стороны: робот на секунду становится наблюдателем, потом возвращается на место."""
    s = bot.state()
    srv.send(f"gamemode spectator {bot.name}")
    srv.send("tp %s %.2f %.2f %.2f facing %.2f %.2f %.2f" % (bot.name, eye[0], eye[1] - 1.62, eye[2], to[0], to[1] - 1.62, to[2]))      # «facing» считает от ног
    time.sleep(3)
    bot.do("clear")
    bot.do("shot " + name)
    srv.send(f"gamemode {s['mode']} {bot.name}")
    srv.send("tp %s %.2f %.2f %.2f" % (bot.name, s["x"], s["y"], s["z"]))


# ---------------------------------------------------------------- подготовка
os.chdir(ROOT)
(ROOT / "run/config").mkdir(parents=True, exist_ok=True)
(ROOT / "run/eula.txt").write_text("eula=true\n")
(ROOT / "run/server.properties").write_text(
    "online-mode=false\nlevel-name=world_robot\nlevel-seed=bpla-shelters\nspawn-protection=16\npause-when-empty-seconds=0\nmax-tick-time=-1\n"
    "white-list=false\nenforce-whitelist=false\ngamemode=creative\nview-distance=8\nsimulation-distance=8\nenforce-secure-profile=false\n")
(ROOT / "run/config/bpla_threat.json").write_text(json.dumps({
    "debug": True, "randomEnabled": False, "ballisticRandom": False, "tccEnabled": False, "concertRandomChancePerDay": 0,
    "concertSongsMin": 2, "concertSongsMax": 2, "concertEncore": False, "villageSheltersEnabled": False, "villageShelterBigChance": 1,
    "ballisticWarningSeconds": 8, "wantedDays": 0.01}))

srv = Server()
A, B = Bot("a", 4101, 101), Bot("b", 4102, 102)
A.ready()
B.ready()
ADDR = "127.0.0.1:25565"
world = {}


def two_players():
    A.join()
    srv.send("op RobotA")
    srv.send("time set 5000")
    srv.send("weather clear")
    srv.send("gamerule send_command_feedback false")
    srv.send("forceload add -560 -110 -350 100")                   # деревня далеко от точки появления: сначала загрузить
    if not srv.ask(f"execute positioned {VX} 64 19 if loaded ~ ~ ~", "Test passed", 5):
        time.sleep(15)
    time.sleep(5)
    put(srv, "RobotA", SX, SZ, -90)
    B.join()
    put(srv, "RobotB", SX + 5, SZ, 90, 5)
    time.sleep(8)
    who = srv.ask("list", r"There are (\d+) of")
    a, b = A.state(), B.state()
    if abs(a["x"] - SX) > 8:
        raise RuntimeError(f"RobotA не попал в деревню: {a['x']:.0f} {a['y']:.0f} {a['z']:.0f}")
    A.do("clear")
    A.do("shot 08_two_players")
    check("two_players", who and who.group(1) == "2" and a["near"].get("minecraft:player") == 2 and b["near"].get("minecraft:player") == 2,
          f"на сервере {who and who.group(1)}; A видит игроков {a['near'].get('minecraft:player')}, B — {b['near'].get('minecraft:player')}")
    at = srv.mark()
    A.do("cmd bpla shelter village")
    m = srv.wait(r"SHELTER_VILLAGE built=(-?\d+)", 30, at)
    check("shelter_village_server", m and int(m.group(1)) >= 2, f"команда игрока на сервере построила укрытий {m and m.group(1)}")
    at = srv.mark()
    B.do("cmd bpla difficulty hard")                               # друг без прав
    time.sleep(2)
    check("friend_cannot_change", "DIFFICULTY SET" not in srv.text(at), "игрок без прав OP сложность не меняет")
    # то же кнопкой на экране настроек (на чужом сервере там только сложность)
    at = srv.mark()
    B.do("settings hard")
    time.sleep(2)
    friend = "DIFFICULTY SET" in srv.text(at)
    A.do("settings hard")
    owner = srv.wait(r"DIFFICULTY SET hard", 5, at)
    check("settings_button_server", owner and not friend, f"кнопка «Тяжело» на экране настроек: у хозяина сервера сработала {bool(owner)}, у друга без прав {friend}")
    srv.send("bpla difficulty normal")


def perf(label):
    """Замер сервера с прошлого такого же замера: когда спросили, сколько прошло тактов, средний, p95 и самый долгий такт, мс."""
    t = time.time()
    m = srv.ask(f"bpla perf {label}", rf"PERF {label} ticks=(\d+) mspt_avg=([\d.]+) p95=([\d.]+) max=([\d.]+)")
    if not m:
        raise RuntimeError("сервер не ответил на замер")
    return (t, int(m.group(1)), *map(float, m.groups()[1:]))


def first_raid():
    """Самая первая облава в мире, и игрока хватают сразу — короче дороги в учебку не бывает. Учебка строится прямо во время облавы.

    Игроки не должны заметить ни стройку, ни приезд: 20 тактов в секунду и без рывков. А чтобы проверить и медленный компьютер, где стройка
    не успевает, всю дорогу начинаем её заново: бус обязан подождать, а не достраивать учебку за один такт."""
    srv.send("clear RobotB")
    srv.send("gamemode survival RobotB")
    perf("calm")
    time.sleep(6)
    calm = perf("calm")
    marks = {"built": r"\[CAMP\] built", "parked": "bus parked at", "check": "document check of RobotB", "passed": "RobotB passed the document check",
             "caught": "player RobotB detained", "in_bus": "RobotB put into the bus", "leaving": "bus leaving", "waits": "bus waits for the camp",
             "arrived": "player RobotB brought to camp"}
    at, t0, seen, rows, met = srv.mark(), time.time(), {}, [], 0
    srv.send(f"execute positioned {VX} 64 {VZ} run bpla tcc raid")
    while time.time() - t0 < 240 and time.time() < seen.get("arrived", time.time()) + 8:
        text = srv.text(at)
        for k, rx in marks.items():
            if k not in seen and re.search(rx, text):
                seen[k] = time.time()
                if k == "caught":
                    B.do("shot 07_detained")                       # на снимке видно, целиком ли влезла подсказка, как вырваться
        srv.send("kill @e[type=minecraft:iron_golem]")             # голем отбил бы облаву
        if "parked" in seen and "check" not in seen and time.time() - max(met, seen["parked"] - 6.5) > 8:
            # игрок стоит прямо там, где они выходят, и не сопротивляется; старший сам к нему подойдёт (distance — только в этом мире, а не в учебке)
            srv.send("execute at @e[type=bpla_threat:bus,distance=0..,limit=1] at @e[type=bpla_threat:tcc,distance=..16,sort=nearest,limit=1] run tp RobotB ~ ~ ~")
            met = time.time()
        if "passed" in seen and "caught" not in seen:              # документы иногда оказываются в порядке — тогда игрок задирается сам
            srv.send("execute at RobotB as @e[type=bpla_threat:tcc,distance=0..,sort=nearest,limit=1] run damage @s 1 minecraft:player_attack by RobotB")
        if "leaving" in seen and "arrived" not in seen and time.time() - seen["leaving"] < 10:
            srv.send("bpla camp build")
            time.sleep(0.2)
        if not rows or time.time() - rows[-1][0] > 2:              # замер помнит 200 тактов (10 с) — спрашиваем чаще, чтобы не потерять ни одного
            rows.append(perf("raid"))
    log = srv.text(at)
    say("облава по секундам: " + ", ".join(f"{k} {v - t0:.0f}" for k, v in sorted(seen.items(), key=lambda e: e[1])))
    if "built" not in seen or "arrived" not in seen:
        raise RuntimeError(f"облава не дошла до конца: {seen}")

    def smooth(part):
        """Замеры → тактов в секунду, такт в среднем, самый долгий такт. Время считаем от предыдущего замера."""
        k = rows.index(part[0])
        ticks = sum(r[1] for r in part)
        return ticks / (part[-1][0] - (rows[k - 1][0] if k else calm[0])), sum(r[1] * r[2] for r in part) / ticks, max(r[4] for r in part)

    # пороги — из самой игры, а не из прошлых прогонов: полная скорость — 20 тактов в секунду, рывок в полсекунды уже виден
    end = next(i for i, r in enumerate(rows) if r[0] >= seen["built"])
    tps, mean, worst = smooth(rows[:end + 1])
    took, road = seen["built"] - t0, seen.get("waits", seen["arrived"]) - t0
    check("camp_build_smooth", tps >= 19 and worst < 500 and took < road - 10, f"учебка построена за {took:.0f} с от начала облавы, а самый быстрый игрок доезжает за {road:.0f} с; "
          f"сервер держал {tps:.1f} такта в секунду из 20, такт в среднем {mean:.0f} мс (до облавы {calm[2]:.0f}), самый долгий {worst:.0f} мс (до облавы {calm[4]:.0f})")
    tps, mean, worst = smooth([r for r in rows if r[0] > seen["leaving"]])
    late = "Can't keep up" in log
    check("first_raid", "waits" in seen and tps >= 19 and worst < 500 and not late,
          f"учебка к приезду не готова: бус подождал {'waits' in seen} ({seen['arrived'] - seen.get('waits', seen['arrived']):.0f} с); от отъезда до учебки и ещё 8 с — {tps:.1f} такта в секунду, "
          f"самый долгий такт {worst:.0f} мс; «Can't keep up» за всю облаву: {'есть' if late else 'нет'}")
    B.hear(seen["arrived"] - 5, "CHAT", "камеру схову", 40)
    srv.send("execute as RobotB at @s run bpla camp escape")
    B.until(lambda s: s.get("dim") == "minecraft:overworld", 20)
    srv.send("gamemode creative RobotB")
    world["decor"], floor = decor()
    world["rebuilt"] = len(re.findall(r"\[CAMP\] building", log))
    check("camp_clean", sum(floor.values()) <= 50, f"после постройки учебки на полу предметов {sum(floor.values())}: {dict(floor.most_common(8))}")


def decor():
    """Картины, рамки и манекены в учебке и всё, что валяется там на полу. Лагерь держим загруженным целиком, пока счёт не перестанет меняться."""
    halves = ("-150 -124 -1 123", "0 -124 149 123")
    for h in halves:
        srv.send(f"execute in bpla_threat:training_camp run forceload add {h}")
    time.sleep(6)                                                  # лишняя картина осыпается за 5
    was, now = None, []
    for _ in range(12):
        was, now = now, []
        for e in ("painting", "item_frame", "armor_stand"):
            m = srv.ask(f"execute in bpla_threat:training_camp if entity @e[distance=0..,type=minecraft:{e}]", r"Test passed[,.] [Cc]ount: (\d+)|Test failed", 5)
            now.append(int(m.group(1) or 0) if m else -1)
        if was == now and sum(now) > 0:
            break
        time.sleep(1.5)
    at = srv.mark()
    srv.send("execute in bpla_threat:training_camp as @e[distance=0..,type=minecraft:item] run data get entity @s Item.id")
    time.sleep(3)
    floor = collections.Counter(re.findall(r'entity data: "minecraft:([a-z_]+)"', srv.text(at)))
    for h in halves:
        srv.send(f"execute in bpla_threat:training_camp run forceload remove {h}")
    return now, floor


def molotov():
    """Ревью, находка 9: Молотов не поджигает защищённую точку появления, а в остальном мире горит."""
    srv.send("forceload add -32 -32 112 32")
    time.sleep(6)
    srv.send("execute positioned 8 64 8 positioned over motion_blocking_no_leaves run setworldspawn ~ ~ ~")
    burnt = []
    for x in (6, 40):                                              # в 2 блоках от точки появления и за пределами её защиты (16 блоков)
        srv.send("gamemode survival RobotB")
        srv.send("clear RobotB")
        srv.send("give RobotB bpla_threat:molotov 4")
        put(srv, "RobotB", x, 6, 0, 35)
        time.sleep(3)
        B.do("use")
        time.sleep(1.5)
        if x == 40:
            B.do("clear")
            B.do("shot 07_molotov")
        s = B.state()
        srv.send("effect give RobotB minecraft:fire_resistance 10")
        m = srv.ask(f"execute positioned {s['x']:.0f} {s['y']:.0f} {s['z']:.0f} run fill ~-10 ~-8 ~-4 ~10 ~6 ~16 minecraft:air replace minecraft:fire", r"filled (\d+) block|No blocks were filled")
        burnt.append((int(m.group(1) or 0) if m else -1, s["items"].get("bpla_threat:molotov", 0)))
    srv.send("gamemode creative RobotB")
    time.sleep(2)                                                  # дальше друг выходит из игры: команда должна успеть дойти
    check("molotov_spawn", burnt[0][0] == 0 and burnt[1][0] > 0 and burnt[0][1] == burnt[1][1] == 3, f"огня у защищённой точки появления {burnt[0][0]}, за её пределами {burnt[1][0]} (бутылок после броска {burnt[0][1]} и {burnt[1][1]})")
    srv.send("forceload remove -32 -32 112 32")


def concert():
    """Опоздавший: зашёл на сервер посреди номера — музыки не слышит, видит, когда следующий, и слышит его сначала и от сцены."""
    B.do("disconnect")
    srv.send("tp RobotA ~ ~ ~")
    put(srv, "RobotA", SX, SZ, -90)
    time.sleep(2)
    t0, at = time.time(), srv.mark()
    A.do("cmd bpla concert stage")
    st = srv.wait(r"on stage at (-?\d+), (-?\d+), (-?\d+)", 10, at)
    stage = tuple(int(v) + 0.5 for v in st.groups())
    n1 = srv.wait(r"number 1/2 starts: track (\d+) \((\d+) s", 40, at)
    began = time.time()
    a1 = A.hear(t0, "SOUND", "concert", 5)
    check("concert_starts", n1 and a1 and near(sound(a1)[1], stage, 4), f"сцена {stage}, RobotA получил музыку {a1 and a1[2]}")
    time.sleep(6)
    B.join()
    tb = time.time()
    put(srv, "RobotB", SX + 1, SZ + 4, -110, 5)
    hint = B.hear(tb, "BAR", "♪", 12)
    left = int(re.search(r"(\d+)", hint[2]).group(1)) if hint else -1
    want = int(n1.group(2)) + 5.5 - (hint[0] - began if hint else 0)
    check("late_hint", hint and abs(left - want) <= 3 and not B.events(tb, "SOUND", "concert"),
          f"опоздавший видит «{hint and hint[2]}» (по часам осталось {want:.0f} с), обрывка музыки нет: {not B.events(tb, 'SOUND', 'concert')}")
    film(srv, A, "06_concert", (stage[0] - 9, stage[1] + 4.5, stage[2] + 5), (stage[0], stage[1] + 1, stage[2]))
    B.do("clear")
    B.do("look %f %f %f" % (stage[0], stage[1] + 1.4, stage[2]))
    B.do("shot 06_concert_late")
    at, t1 = srv.mark(), time.time()
    srv.send("bpla concert next")
    n2 = srv.wait(r"number 2/2 starts: track (\d+) .*music for (\d+) players", 20, at)
    a2, b2 = A.hear(t1, "SOUND", "concert", 3), B.hear(t1, "SOUND", "concert", 3)
    check("late_hears_next", n2 and n2.group(2) == "2" and a2 and b2 and sound(a2) == sound(b2) and near(sound(b2)[1], stage, 4) and abs(a2[0] - b2[0]) < 1
          and ("track_" + n2.group(1)) in b2[2],
          f"второй номер: музыка для {n2 and n2.group(2)} игроков; опоздавший получил {b2 and b2[2]}, хозяин {a2 and a2[2]}")
    world["stage"] = stage
    time.sleep(8)
    film(srv, A, "06_concert_second", (stage[0] - 5, stage[1] + 2.6, stage[2] + 2.5), (stage[0], stage[1] + 1.2, stage[2]))


def concert_shelter():
    """Тревога посреди номера: музыка обрывается у обоих, дива уводит всех вниз, номер звучит в укрытии."""
    t0, at = time.time(), srv.mark()
    A.do("cmd bpla shelter drill 60")
    go = srv.wait(r"moving to shelter (\w+) at (-?\d+), (-?\d+), (-?\d+), (\d+) spectators", 10, at)
    if not go:
        check("concert_to_shelter", False, "концерт не пошёл в укрытие")
        return
    down = tuple(int(v) + 0.5 for v in go.groups()[1:4])
    stopped = [bool(b.hear(t0, "STOP", "concert", 5)) for b in (A, B)]
    time.sleep(2)
    A.do("shot 06_concert_alarm")
    start, end = None, time.time() + 60
    while not start and time.time() < end:                         # друг спускается вместе с жителями
        srv.send(f"execute positioned {down[0]} {down[1]} {down[2]} as @e[type=minecraft:villager,limit=1,sort=nearest,distance=2.5..6] at @s run tp RobotB ~ ~ ~")
        start = srv.wait(r"number 2/2 starts in shelter (\w+): track (\d+)", 1, at)
    b = B.hear(t0, "SOUND", "concert", 5)
    people = srv.wait(r"everyone is in the shelter after (\d+) s: (\d+) villagers inside", 2, at)
    seats = 3 if go.group(1) == "big" else 2                       # в погребе шесть мест, половину занимают артисты
    check("concert_to_shelter", all(stopped) and start and b and near(sound(b)[1], down, 4) and sound(b)[1][1] < world["stage"][1],
          f"музыка оборвалась у обоих {stopped}; номер начат внизу ({go.group(1)}) в {down}, друг получил {b and b[2]}")
    check("concert_audience", people and int(people.group(2)) >= seats, f"в укрытии зрителей-жителей {people and people.group(2)} (надо не меньше {seats})")
    time.sleep(5)
    crowd = json.loads(B.do("crowd %f %f %f 9" % down))
    b = B.state()
    check("friend_in_shelter", crowd[0] >= seats and abs(b["y"] - down[1]) < 3, f"друг внизу (y={b['y']:.0f}), рядом с дивой жителей {crowd[0]:.0f}")
    if crowd[0]:
        away = max(1.0, ((crowd[1] - down[0]) ** 2 + (crowd[3] - down[2]) ** 2) ** 0.5)
        k = max(4.0, away) / away                                  # из-за спин публики
        film(srv, B, "06_concert_shelter", (down[0] + (crowd[1] - down[0]) * k, down[1] + 2.0, down[2] + (crowd[3] - down[2]) * k), (down[0], down[1] + 0.9, down[2]))
    lost = srv.mark()
    srv.send("bpla concert next")
    end = srv.wait(r"\[CONCERT\] finished: (\w+)", 120, lost)
    time.sleep(2)
    a = A.state()
    check("concert_ends", end and end.group(1) == "bowed" and "bpla_threat:performer" not in a["near"], f"конец: {end and end.group(1)}, артистов не осталось")


def alarm_two():
    """Боевая тревога: оба получают сирену, надпись и подсказку про укрытие — сначала крупно, а когда погаснет чат, над панелью."""
    t0 = time.time()
    A.do("cmd bpla start small")
    got = {b.name: [bool(b.hear(t0, "ESOUND", "alert.siren", 5)), bool(b.hear(t0, "TITLE", "УГРОЗА БПЛА", 3)), bool(b.hear(t0, "SUB", "крыт", 2))] for b in (A, B)}
    time.sleep(max(0, t0 + 2.5 - time.time()))
    A.do("shot 08_alarm_two")
    time.sleep(max(0, t0 + 6 - time.time()))                       # надпись уже погасла, чат ещё висит
    A.do("shot 08_alarm_two_later")
    time.sleep(max(0, t0 + 10.5 - time.time()))
    for b in (A, B):
        got[b.name].append(not b.events(t0, "BAR", "крыт")[:1] or b.events(t0, "BAR", "крыт")[0][0] > t0 + 9)
        got[b.name].append(bool(b.hear(t0 + 10, "BAR", "крыт", 3)))
    t1 = time.time()
    srv.send("bpla stop")
    clear = [bool(b.hear(t1, "ESOUND", "alert.clear", 5)) for b in (A, B)]
    check("alarm_two", all(all(v) for v in got.values()) and all(clear), f"сирена, надпись, подсказка сразу и крупно, под чатом её нет, через 10 с она над панелью: {got}; отбой {clear}")


def ballistic_two():
    """Баллистика: своя сирена, надпись и подсказка про укрытие у обоих, названия ракет — на языке игрока, прилёты сосчитаны, отбой."""
    A.do("clear")                                                  # в игре между тревогами проходят минуты, а не секунды: старый чат давно погас
    t0 = time.time()
    A.do("cmd bpla ballistic 2 kinzhal")
    time.sleep(max(0, t0 + 2.5 - time.time()))
    A.do("shot 08_ballistic")
    got = {b.name: [bool(b.hear(t0, "ESOUND", "ballistic.siren", 5)), bool(b.hear(t0, "TITLE", "БАЛЛИСТИКА", 3)), bool(b.hear(t0, "SUB", "крыт", 1)),
                    bool(b.hear(t0, "CHAT", "Отбой баллистической", 40)), bool(b.hear(t0, "CHAT", "прилётов — 2", 1))] for b in (A, B)}
    named = [b.events(t0, "CHAT", "Пуски:") for b in (A, B)]
    names = [n[0][2] if n else None for n in named]
    check("ballistic_two", all(all(v) for v in got.values()) and all(n and n.endswith("Пуски: Кинжал ×2") for n in names),
          f"сирена, надпись, подсказка, отбой, два прилёта: {got}; что написано игрокам: {names}")
    srv.send("bpla restore")                                       # дальше сценарии идут на целой площадке
    time.sleep(5)


DIAMONDS = 7


def pack(mode):
    srv.send("clear RobotB")
    srv.send(f"gamemode {mode} RobotB")
    srv.send("effect give RobotB minecraft:instant_health 1 10")
    srv.send(f"give RobotB minecraft:diamond {DIAMONDS}")
    srv.send("item replace entity RobotB armor.chest with minecraft:diamond_chestplate")
    time.sleep(1)


def to_camp():
    t0, at = time.time(), srv.mark()
    put(srv, "RobotB", SX + 2, SZ + 4)
    time.sleep(1)
    srv.send("execute as RobotB at @s run bpla camp go")
    srv.wait(r"player RobotB brought to camp", 40, at)
    if not B.hear(t0, "CHAT", "камеру схову", 60):
        raise RuntimeError("RobotB не доехал до учебки")
    return B.state()


def mine(s):
    return s.get("items", {}).get("minecraft:diamond", 0), s.get("items", {}).get("minecraft:diamond_chestplate", 0)


def home_with_items(s):
    return s.get("dim") == "minecraft:overworld" and s.get("mode") == "survival" and mine(s) == (DIAMONDS, 1)


def offline_strike():
    """Учебка и вещи друга: вышел из игры в бусе (находка 7), погиб с keepInventory (8), не был в сети во время удара (2)."""
    pack("survival")
    put(srv, "RobotB", SX + 2, SZ + 4)
    time.sleep(1)
    t0, at = time.time(), srv.mark()
    srv.send("execute as RobotB at @s run bpla camp go")
    srv.wait(r"player RobotB brought to camp", 40, at)
    time.sleep(1.5)
    ride, early = B.state(), B.events(t0, "CHAT", "камеру схову")
    B.do("disconnect")                                             # вышел прямо в бусе
    time.sleep(1)
    t0 = time.time()
    B.join()
    came = B.hear(t0, "CHAT", "камеру схову", 45)
    time.sleep(1)
    s = B.state()
    check("left_in_bus", ride["dim"] == "bpla_threat:training_camp" and not early and came and s["dim"] == "bpla_threat:training_camp"
          and not s["wall"] and s["health"] >= ride["health"] >= 20, f"вышел из игры в бусе (ещё не доехал {not early}), вернулся: у КПП через {came[0] - t0 if came else -1:.0f} с, измерение {s['dim']}, в стене {s['wall']}, здоровье {ride['health']:.0f} → {s['health']:.0f}")
    check("camp_locker", s["dim"] == "bpla_threat:training_camp" and mine(s) == (0, 0) and s["items"].get("minecraft:leather_chestplate") == 1,
          f"в учебке: измерение {s['dim']}, при себе {s['items']}")
    B.do("shot 07_camp_friend")
    srv.send("item replace entity RobotB armor.chest with minecraft:diamond_chestplate")      # достал из шкафчика свою кирасу и надел
    srv.send("gamerule keep_inventory true")
    time.sleep(1)
    srv.send("kill RobotB")
    B.until(lambda s: s.get("health", 1) <= 0, 10)
    B.do("respawn")
    time.sleep(3)
    s = B.state()
    own = srv.ask("execute if items entity RobotB armor.chest minecraft:diamond_chestplate", r"Test passed", 3)
    helmet = srv.ask("execute if items entity RobotB armor.head minecraft:leather_helmet", r"Test passed", 3)
    check("keep_armor", own and helmet and s["dim"] == "bpla_threat:training_camp", f"погиб в учебке с keepInventory: очнулся в {s['dim']}, своя кираса на месте {bool(own)}, форма на остальном {bool(helmet)}")
    srv.send("gamerule keep_inventory false")
    srv.send("item replace entity RobotB armor.chest with minecraft:air")                     # дальше считаем только то, что лежит в шкафчике
    time.sleep(1)
    B.do("disconnect")
    at = srv.mark()
    srv.send("bpla camp strike")
    time.sleep(1)
    srv.send("tick sprint 1800")
    hit = srv.wait(r"\[CAMP\] strike\b(?! alert)", 60, at)
    time.sleep(6)
    srv.wait(r"Sprint completed", 40, at)
    B.join()
    s = B.until(lambda s: s.get("health", 1) <= 0, 20)
    late = s.get("health", 1) <= 0
    check("too_late", hit and late, f"удар прошёл без игрока: {bool(hit)}; вернулся в учебку после удара — {'погиб, как и задумано' if late else 'остался жив'}")
    if late:
        B.do("clear")
        B.do("shot 07_too_late")
        B.do("respawn")
    s = B.until(home_with_items, 20)
    B.do("clear")
    B.do("shot 07_items_back")
    check("offline_items", hit and home_with_items(s), f"вещи из шкафчика: измерение {s.get('dim')}, режим {s.get('mode')}, алмазы и кираса {mine(s)} (надо ({DIAMONDS}, 1))")
    srv.send("bpla restore")
    late = srv.text(at).split("[CAMP] built")[-1].count("[BAL] прилёт")
    a, (b, floor) = world["decor"], decor()
    check("camp_decor", a == b and sum(a) > 100 and not late, f"картин, рамок и манекенов в учебке {a}, хотя стройку начинали {world['rebuilt']} раз; после удара и новой постройки {b}; "
          f"ракет того удара, упавших уже на новую постройку, {late} (на полу после взрывов предметов {sum(floor.values())})")


def crash():
    """Сервер убит без остановки: воронка с сундуком и сложность — после сохранения мира, вещи в шкафчике — сразу после выхода игрока."""
    global srv
    A.do("cmd bpla difficulty hard")
    x, z = SX + 6, SZ + 1
    srv.send(f"execute positioned {x} 64 {z} positioned over motion_blocking_no_leaves run setblock ~ ~ ~ minecraft:chest")
    srv.send(f"execute positioned {x} 64 {z} positioned over motion_blocking_no_leaves positioned ~ ~-1 ~ run item replace block ~ ~ ~ container.0 with minecraft:emerald 11")
    y = srv.ask(f"execute positioned {x} 64 {z} positioned over motion_blocking_no_leaves run summon minecraft:marker ~ ~-1 ~ {{Tags:[\"robot\"]}}", r"Summoned|summoned", 3)
    pos = srv.ask("data get entity @e[type=minecraft:marker,tag=robot,limit=1] Pos", r"\[(-?[\d.]+)d, (-?[\d.]+)d, (-?[\d.]+)d\]")
    cx, cy, cz = (int(float(v) // 1) for v in pos.groups())
    chest = f"{cx} {cy} {cz}"
    full = srv.ask(f"execute if items block {chest} container.0 minecraft:emerald", r"Test passed", 4)
    srv.send(f"execute positioned {cx} {cy} {cz} run bpla missile")
    time.sleep(7)
    gone = srv.ask(f"execute unless block {chest} minecraft:chest", r"Test passed", 4)
    A.do("look %d %d %d" % (cx, cy, cz))
    A.do("clear")
    A.do("shot 07_crater")
    srv.ask("save-all flush", r"Saved the game", 60)
    pack("survival")
    to_camp()
    B.do("disconnect")                                            # вышел — и сразу после этого сервер упал, мир с тех пор не сохранялся
    time.sleep(2)
    srv.kill()
    dropped = A.until(lambda s: not s["online"], 40)
    A.do("shot 07_server_down")
    A.do("disconnect")
    srv = Server()
    hard = srv.ask("bpla difficulty", r"DIFFICULTY (\w+) ")
    check("crash_difficulty", hard and hard.group(1) == "hard", f"сложность после падения сервера: {hard and hard.group(1)}")
    A.join()
    put(srv, "RobotA", SX, SZ, -90)
    back = None
    end = time.time() + 60
    while not back and time.time() < end:
        back = srv.ask(f"execute if items block {chest} container.0 minecraft:emerald", r"Test passed", 2)
    A.do("look %d %d %d" % (cx, cy, cz))
    A.do("clear")
    A.do("shot 07_after_crash")
    check("crash_crater", full and gone and back, f"сундук был {bool(full)}, взорван {bool(gone)}, после падения сервера вернулся с вещами {bool(back)}; A увидел обрыв связи: {not dropped['online']}")
    B.join()
    time.sleep(3)
    s = B.state()
    session = srv.ask("bpla camp status", r"игроков (\d+)")
    srv.send("bpla camp strike")
    time.sleep(1)
    srv.send("tick sprint 1800")
    s2 = B.until(lambda s: s.get("health", 1) <= 0 or home_with_items(s), 50)
    if s2.get("health", 1) <= 0:
        B.do("respawn")
    s2 = B.until(home_with_items, 15)
    check("crash_locker", home_with_items(s2), f"после падения: измерение {s.get('dim')}, мод помнит пленников {session and session.group(1)}; "
          f"в итоге измерение {s2.get('dim')}, режим {s2.get('mode')}, алмазы и кираса {mine(s2)} (надо ({DIAMONDS}, 1))")
    # и обратный случай: вещи только что вернулись, друг вышел, сервер снова упал — второй раз их не выдадут
    B.do("disconnect")
    time.sleep(2)
    srv.kill()
    A.until(lambda s: not s["online"], 40)
    A.do("disconnect")
    srv = Server()
    A.join()
    B.join()
    time.sleep(6)
    s = B.state()
    check("crash_no_copies", home_with_items(s), f"после второго падения: измерение {s.get('dim')}, режим {s.get('mode')}, алмазы и кираса {mine(s)} (надо ({DIAMONDS}, 1), не больше)")


def java(*a):
    return subprocess.run(["jcmd", str(srv.pid), *a], capture_output=True, text=True, timeout=120).stdout


def heap():
    java("GC.run")
    time.sleep(2)
    t = java("GC.heap_info")
    m = re.search(r"used (\d+)K", t)
    return int(m.group(1)) // 1024 if m else -1


def rss():
    return int(re.search(r"VmRSS:\s+(\d+)", pathlib.Path(f"/proc/{srv.pid}/status").read_text()).group(1)) // 1024


def load():
    """10 минут: два игрока в деревне, «тяжело», рой за роем, баллистика, облава, концерты."""
    srv.send("bpla difficulty hard")
    srv.send("gamemode creative @a")
    srv.send("kill @e[type=minecraft:marker,tag=robot]")
    srv.send("time set 1000")
    put(srv, "RobotA", SX, SZ, -90)
    put(srv, "RobotB", VX + 20, -15)
    time.sleep(5)
    base = heap()
    rows, t0, log0 = [], time.time(), srv.mark()
    g0 = A.state()["time"]
    big = 0
    nxt = {"big": 0, "ballistic": 45, "raid": 150, "concert": 20, "perf": 30}
    shot = False
    while time.time() - t0 < LOAD_SECONDS:
        t = time.time() - t0
        if t >= nxt["big"]:
            srv.send("bpla start big")
            nxt["big"] = t + 75
            big += 1
        if t >= nxt["ballistic"]:
            srv.send(f"execute positioned {VX} 64 40 run bpla ballistic 7")
            nxt["ballistic"] = t + 90
        if t >= nxt["raid"]:
            srv.send(f"execute positioned {VX} 64 {VZ} run bpla tcc raid")
            nxt["raid"] = t + 200
        if t >= nxt["concert"]:
            srv.send(f"execute positioned {VX} 64 12 positioned over motion_blocking_no_leaves run bpla concert stage")
            nxt["concert"] = t + 60
        if t >= nxt["perf"]:
            m = srv.ask(f"bpla perf load_{int(t)}", r"PERF load_\d+ ticks=\d+ mspt_avg=([\d.]+) p95=([\d.]+) max=([\d.]+) .*entities=(\d+) tcc=(\d+) protesters=\d+ drones=(\d+)")
            if m:
                rows.append([int(t), *map(float, m.groups()), rss()])
                say("нагрузка %d с: %.1f мс на такт, p95 %.1f, max %.1f; существ %d, ТЦК %d, дронов %d; память %d МБ" % tuple(rows[-1]))
            nxt["perf"] = t + 30
        if not shot and t > 108:                                   # второй рой уже над деревней
            film(srv, A, "09_load", (VX + 28, 92, VZ + 34), (VX - 4, 66, VZ))
            shot = True
        time.sleep(1)
    dt = time.time() - t0
    g1 = A.state()["time"]
    tps = (g1 - g0) / dt
    srv.send("bpla stop")
    srv.send("bpla concert stop")
    srv.send("bpla tcc stop")
    time.sleep(10)
    after = heap()
    alive = A.state()["online"] and B.state()["online"]
    mspt = sum(r[1] for r in rows) / max(1, len(rows))
    p95 = max(r[2] for r in rows)
    worst = max(r[3] for r in rows)
    (OUT / "load.json").write_text(json.dumps({"rows": rows, "tps": tps, "heap_mb": [base, after]}))
    check("load_tps", tps >= 19 and mspt < 40 and alive, f"{dt / 60:.0f} мин, больших налётов {big}: TPS {tps:.1f} из 20, такт в среднем {mspt:.1f} мс (предел 50), худшие p95 {p95:.0f} и пик {worst:.0f} мс; "
          f"дронов разом до {int(max(r[6] for r in rows))}, оба игрока на месте {alive}")
    log = srv.text(log0)
    under = len(re.findall(r"number \d/\d starts in shelter", log))
    check("load_concert", under >= 1 and "tick failed" not in log, f"концертов под настоящим налётом спустилось в укрытие {under}, сбоев в тактах мода нет")
    check("load_memory", 0 < after < base + 200, f"занято после сборки мусора: {base} → {after} МБ; процесс {rows[0][7]} → {rows[-1][7]} МБ")


try:
    part("two_players", two_players)
    part("first_raid", first_raid)
    part("molotov", molotov)
    part("concert", concert)
    part("concert_shelter", concert_shelter)
    part("alarm_two", alarm_two)
    part("ballistic_two", ballistic_two)
    part("offline_strike", offline_strike)
    part("crash", crash)
    if LOAD:
        part("load", load)
    keys = [b.do("keys") for b in (A, B)]
    check("translated_server", keys == ["[]", "[]"], f"надписи без перевода: {keys}")
finally:
    for b in (A, B):
        try:
            b.do("disconnect")
            b.do("quit")
        except Exception as e:
            say(f"{b.name}: {e}")
    try:
        srv.stop()
    except Exception as e:
        say(f"сервер: {e}")
    for b in (A, B):
        try:
            b.proc.wait(60)
        except Exception:
            b.proc.kill()
say(f"ИТОГ: проверок {total}, провалено {len(failed)} {failed}")
sys.exit(1 if failed else 0)
