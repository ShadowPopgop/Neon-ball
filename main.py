from kivy.app import App
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.boxlayout import BoxLayout
from kivy.graphics import Color, Ellipse, Line, Rectangle
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.core.audio import SoundLoader
import random
import math
import wave
import struct
import os

Window.clearcolor = (0.02, 0.02, 0.05, 1)


def make_wav(filename, freq_start, freq_end, duration, vol=0.25, noise=False):
    path = os.path.join(App.get_running_app().user_data_dir, filename)
    if os.path.exists(path):
        return SoundLoader.load(path)

    rate = 22050
    n = int(rate * duration)
    with wave.open(filename, "w") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(rate)
        frames = bytearray()
        for i in range(n):
            t = i / n
            freq = freq_start + (freq_end - freq_start) * t
            val = random.uniform(-1, 1) if noise else math.sin(2 * math.pi * freq * (i / rate))
            frames += struct.pack("<h", int(val * (1 - t) * vol * 32767))
        f.writeframes(frames)
    return SoundLoader.load(filename)


class NeonGame(FloatLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.snd_shoot = make_wav("snd_shoot.wav", 650, 220, 0.07, 0.14)
        self.snd_boom = make_wav("snd_boom.wav", 160, 40, 0.18, 0.28, noise=True)
        self.snd_lvl = make_wav("snd_lvl.wav", 400, 950, 0.25, 0.25)

        self.best_score = self.load_record()
        self.selected_class = "striker"
        self.ui_label = Label(
            text="", font_size="14sp", bold=True, color=(0, 1, 0.85, 1),
            pos_hint={"center_x": 0.5, "top": 0.94}, size_hint=(0.95, 0.05)
        )
        self.add_widget(self.ui_label)
        self.menu_box = None
        self.init_vars()
        self.show_class_select()
        Clock.schedule_interval(self.update, 1.0 / 60.0)

    def load_record(self):
        try:
            with open("neon_record.txt", "r") as f: return int(f.read().strip())
        except Exception: return 0

    def save_record(self, val):
        if val > self.best_score:
            self.best_score = val
            try:
                with open("neon_record.txt", "w") as f: f.write(str(val))
            except Exception: pass

    def play_snd(self, snd):
        if snd: snd.stop(); snd.play()

    def init_vars(self):
        self.player_pos = [0.0, 0.0]
        self.player_color = (0, 1, 0.8, 1)
        self.player_speed = 8.0
        self.hp = 100.0; self.max_hp = 100.0
        self.dash_cd = 0; self.dash_max_cd = 75; self.dash_timer = 0
        self.dash_vec = [0.0, 0.0]; self.last_tap_time = 0
        self.ram_damage = False
        self.trail = []

        self.bullets = []; self.enemy_bullets = []; self.enemies = []
        self.particles = []; self.gems = []; self.barrels = []
        self.lightnings = []; self.black_holes = []
        self.stars = [(random.uniform(-2500, 2500), random.uniform(-2500, 2500), random.uniform(1.5, 3.5)) for _ in range(150)]

        self.bullet_count = 1; self.fire_rate = 14; self.magnet_radius = 220
        self.orbital_layers = 0; self.orbital_angle = 0.0
        self.lightning_lvl = 0; self.lightning_timer = 0
        self.bh_lvl = 0; self.bh_timer = 0

        self.shoot_timer = 0; self.spawn_timer = 0; self.boss_timer = 0
        self.shake = 0; self.score = 0; self.combo = 0; self.max_combo = 0
        self.combo_timer = 0; self.xp = 0; self.xp_next = 60; self.level = 1
        self.paused = True
        self.touch_active = False; self.touch_start = (0, 0); self.move_vec = [0.0, 0.0]
    def show_class_select(self, *args):
        if self.menu_box: self.remove_widget(self.menu_box)
        self.init_vars()
        self.menu_box = BoxLayout(
            orientation="vertical", spacing=16, padding=25,
            size_hint=(0.88, 0.58), pos_hint={"center_x": 0.5, "center_y": 0.5}
        )
        title = Label(text="ВЫБЕРИ КОРАБЛЬ", font_size="22sp", bold=True, color=(0, 1, 0.9, 1), size_hint=(1, 0.25))
        self.menu_box.add_widget(title)
        classes = [
            ("ШТУРМОВИК (2 пули, быстрый рывок)", "striker", (0, 0.7, 0.6, 1)),
            ("ТЕСЛА (Молния на старте + магнит)", "tesla", (0.1, 0.5, 0.9, 1)),
            ("ДЖАГГЕРНАУТ (200 HP, таран, орбитал)", "jugger", (0.9, 0.4, 0.1, 1)),
        ]
        for text, cid, col in classes:
            btn = Button(text=text, font_size="15sp", bold=True, background_normal="", background_color=col)
            btn.bind(on_release=lambda inst, c=cid: self.start_with_class(c))
            self.menu_box.add_widget(btn)
        self.add_widget(self.menu_box)

    def start_with_class(self, cid):
        self.selected_class = cid
        if cid == "striker":
            self.bullet_count = 2; self.dash_max_cd = 45; self.player_speed = 9.0
            self.player_color = (0, 1, 0.8, 1)
        elif cid == "tesla":
            self.lightning_lvl = 1; self.magnet_radius = 340
            self.player_color = (0.2, 0.7, 1, 1)
        elif cid == "jugger":
            self.max_hp = 200.0; self.hp = 200.0; self.orbital_layers = 1; self.ram_damage = True
            self.player_color = (1, 0.5, 0.1, 1)
        if self.menu_box:
            self.remove_widget(self.menu_box); self.menu_box = None
        self.paused = False

    def on_touch_down(self, touch):
        if self.paused: return super().on_touch_down(touch)
        now = Clock.get_time()
        if now - self.last_tap_time < 0.28 and self.dash_cd <= 0:
            self.dash_timer = 12; self.dash_cd = self.dash_max_cd
            dx, dy = touch.x - Window.width / 2, touch.y - Window.height / 2
            d = math.hypot(dx, dy) or 1
            self.dash_vec = [dx / d, dy / d]
            self.spawn_particles(self.player_pos[0], self.player_pos[1], self.player_color, 20)
        self.last_tap_time = now
        self.touch_active = True; self.touch_start = (touch.x, touch.y)
        return True

    def on_touch_move(self, touch):
        if not self.touch_active or self.paused: return
        dx, dy = touch.x - self.touch_start[0], touch.y - self.touch_start[1]
        dist = math.hypot(dx, dy)
        if dist > 0:
            clamped = min(dist, 90.0) / 90.0
            self.move_vec = [(dx / dist) * clamped, (dy / dist) * clamped]
        return True

    def on_touch_up(self, touch):
        self.touch_active = False; self.move_vec = [0.0, 0.0]
        return True

    def spawn_particles(self, x, y, color, count=14):
        for _ in range(count):
            a = random.uniform(0, math.pi * 2); s = random.uniform(3, 12)
            self.particles.append({"pos": [x, y], "vel": [math.cos(a) * s, math.sin(a) * s], "life": random.randint(14, 26), "color": color})

    def show_game_over(self):
        self.paused = True; self.touch_active = False
        self.save_record(self.score)
        self.menu_box = BoxLayout(
            orientation="vertical", spacing=18, padding=25,
            size_hint=(0.85, 0.5), pos_hint={"center_x": 0.5, "center_y": 0.5}
        )
        stats = Label(
            text=f"GAME OVER\n\nСЧЕТ: {self.score}\nРЕКОРД: {self.best_score}\nLVL {self.level} | MAX COMBO x{max(1, self.max_combo // 5)}",
            font_size="18sp", bold=True, halign="center", color=(1, 0.3, 0.5, 1)
        )
        btn = Button(text="ВЫБРАТЬ КОРАБЛЬ", font_size="18sp", bold=True, size_hint=(1, 0.35), background_normal="", background_color=(0, 0.75, 0.65, 1))
        btn.bind(on_release=self.show_class_select)
        self.menu_box.add_widget(stats); self.menu_box.add_widget(btn)
        self.add_widget(self.menu_box)

    def show_perks(self):
        self.paused = True; self.touch_active = False; self.move_vec = [0.0, 0.0]
        self.play_snd(self.snd_lvl)
        self.menu_box = BoxLayout(
            orientation="vertical", spacing=16, padding=25,
            size_hint=(0.86, 0.48), pos_hint={"center_x": 0.5, "center_y": 0.5}
        )
        pool = [
            ("+1 ПУЛЯ (ВЕЕР)", "multishot"),
            ("СКОРОСТРЕЛЬНОСТЬ +25%", "firerate"),
            ("СКОРОСТЬ + МАГНИТ", "speed"),
            ("ХИЛ +60 HP И ЩИТ", "heal"),
            (f"ЦЕПНАЯ МОЛНИЯ (УР.{self.lightning_lvl + 1})", "lightning"),
            (f"ЧЕРНАЯ ДЫРА (УР.{self.bh_lvl + 1})", "blackhole"),
        ]
        if self.orbital_layers < 3:
            lbl = "ЭВОЛЮЦИЯ: ОГНЕННЫЙ ВИХРЬ (3/3)" if self.orbital_layers == 2 else f"ОРБИТАЛ: СЛОЙ {self.orbital_layers + 1}/3"
            pool.append((lbl, "orbital"))
        for title, p_type in random.sample(pool, 3):
            btn = Button(text=title, font_size="16sp", bold=True, background_normal="", background_color=(0.05, 0.55, 0.5, 0.95))
            btn.bind(on_release=lambda inst, t=p_type: self.apply_perk(t))
            self.menu_box.add_widget(btn)
        self.add_widget(self.menu_box)

    def apply_perk(self, p_type):
        if p_type == "multishot": self.bullet_count += 1
        elif p_type == "firerate": self.fire_rate = max(4, int(self.fire_rate * 0.75))
        elif p_type == "speed": self.player_speed += 1.4; self.magnet_radius += 75
        elif p_type == "heal": self.max_hp += 25; self.hp = min(self.max_hp, self.hp + 70)
        elif p_type == "lightning": self.lightning_lvl += 1
        elif p_type == "blackhole": self.bh_lvl += 1
        elif p_type == "orbital" and self.orbital_layers < 3: self.orbital_layers += 1
        if self.menu_box: self.remove_widget(self.menu_box); self.menu_box = None
        self.paused = False
    def damage_enemy(self, e, dmg):
        e["hp"] -= dmg
        if e["hp"] <= 0 and e in self.enemies:
            self.enemies.remove(e)
            self.play_snd(self.snd_boom)
            is_boss = e["type"] == "boss"
            self.spawn_particles(e["pos"][0], e["pos"][1], (1, 0.2, 0.5, 1), 50 if is_boss else 14)
            gem_count = 15 if is_boss else (3 if e["type"] == "tank" else 1)
            for _ in range(gem_count):
                self.gems.append({"pos": [e["pos"][0] + random.uniform(-25, 25), e["pos"][1] + random.uniform(-25, 25)], "val": 20})
            self.combo += 1; self.max_combo = max(self.max_combo, self.combo); self.combo_timer = 150
            self.score += (600 if is_boss else 10) * max(1, self.combo // 5)
            if self.score > self.best_score: self.best_score = self.score
            self.shake = 22 if is_boss else 7

    def update(self, dt):
        if self.paused: return
        w, h = Window.width, Window.height
        if self.dash_cd > 0: self.dash_cd -= 1
        if self.combo_timer > 0: self.combo_timer -= 1
        else: self.combo = 0

        if self.dash_timer > 0:
            self.dash_timer -= 1
            self.player_pos[0] += self.dash_vec[0] * 24; self.player_pos[1] += self.dash_vec[1] * 24
        else:
            self.player_pos[0] += self.move_vec[0] * self.player_speed; self.player_pos[1] += self.move_vec[1] * self.player_speed

        self.trail.append(list(self.player_pos))
        if len(self.trail) > 14: self.trail.pop(0)

        if len(self.barrels) < 6 and random.random() < 0.02:
            a = random.uniform(0, math.pi * 2); d = random.uniform(400, 1100)
            self.barrels.append({"pos": [self.player_pos[0] + math.cos(a) * d, self.player_pos[1] + math.sin(a) * d]})

        # Спавн врагов (Бегуны, Танки, Стрелки, Боссы)
        self.spawn_timer += 1; self.boss_timer += 1
        if self.spawn_timer >= max(10, 28 - self.level):
            self.spawn_timer = 0
            a = random.uniform(0, math.pi * 2); d = math.hypot(w, h) * 0.65
            r = random.random()
            etype = "tank" if r < 0.16 else ("shooter" if r < 0.32 else "runner")
            hp_val = (70 + self.level * 18) if etype == "tank" else (25 + self.level * 5)
            self.enemies.append({
                "pos": [self.player_pos[0] + math.cos(a) * d, self.player_pos[1] + math.sin(a) * d],
                "speed": 2.2 if etype == "tank" else (2.6 if etype == "shooter" else random.uniform(3.3, 5.2)),
                "hp": hp_val, "max_hp": hp_val,
                "rad": 34 if etype == "tank" else (24 if etype == "shooter" else 20),
                "type": etype, "pulse": random.uniform(0, 6.28), "cd": random.randint(60, 140)
            })
        if self.boss_timer >= 2200:
            self.boss_timer = 0
            a = random.uniform(0, math.pi * 2)
            bhp = 700 + self.level * 160
            self.enemies.append({
                "pos": [self.player_pos[0] + math.cos(a) * 650, self.player_pos[1] + math.sin(a) * 650],
                "speed": 2.1, "hp": bhp, "max_hp": bhp, "rad": 55, "type": "boss", "pulse": 0, "cd": 90
            })

        # Черная дыра
        if self.bh_lvl > 0:
            self.bh_timer += 1
            if self.bh_timer >= max(180, 420 - self.bh_lvl * 40):
                self.bh_timer = 0
                a = random.uniform(0, math.pi * 2); d = random.uniform(120, 280)
                self.black_holes.append({"pos": [self.player_pos[0] + math.cos(a) * d, self.player_pos[1] + math.sin(a) * d], "life": 130 + self.bh_lvl * 20})

        for bh in self.black_holes[:]:
            bh["life"] -= 1
            if bh["life"] <= 0: self.black_holes.remove(bh); continue
            for e in self.enemies[:]:
                dist = math.hypot(bh["pos"][0] - e["pos"][0], bh["pos"][1] - e["pos"][1])
                if dist < 380:
                    ang = math.atan2(bh["pos"][1] - e["pos"][1], bh["pos"][0] - e["pos"][0])
                    e["pos"][0] += math.cos(ang) * 6.5; e["pos"][1] += math.sin(ang) * 6.5
                    if dist < 60: self.damage_enemy(e, 1.8 + self.bh_lvl * 0.7)

        # Цепная молния
        if self.lightning_lvl > 0 and self.enemies:
            self.lightning_timer += 1
            if self.lightning_timer >= max(30, 90 - self.lightning_lvl * 12):
                self.lightning_timer = 0
                targets = sorted(self.enemies, key=lambda e: math.hypot(e["pos"][0] - self.player_pos[0], e["pos"][1] - self.player_pos[1]))[:2 + self.lightning_lvl]
                prev = list(self.player_pos)
                for t in targets:
                    if math.hypot(t["pos"][0] - prev[0], t["pos"][1] - prev[1]) < 460:
                        self.lightnings.append({"p1": prev, "p2": list(t["pos"]), "life": 10})
                        prev = list(t["pos"])
                        self.damage_enemy(t, 24 + self.lightning_lvl * 12)
        for l in self.lightnings[:]:
            l["life"] -= 1
            if l["life"] <= 0: self.lightnings.remove(l)
        # Автострельба
        self.shoot_timer += 1
        if self.shoot_timer >= self.fire_rate and self.enemies:
            self.shoot_timer = 0
            nearest = min(self.enemies, key=lambda e: math.hypot(e["pos"][0] - self.player_pos[0], e["pos"][1] - self.player_pos[1]))
            if math.hypot(nearest["pos"][0] - self.player_pos[0], nearest["pos"][1] - self.player_pos[1]) < max(w, h):
                self.play_snd(self.snd_shoot)
                ba = math.atan2(nearest["pos"][1] - self.player_pos[1], nearest["pos"][0] - self.player_pos[0])
                for i in range(self.bullet_count):
                    a = ba + (i - (self.bullet_count - 1) / 2) * 0.15
                    self.bullets.append({"pos": list(self.player_pos), "vel": [math.cos(a) * 17, math.sin(a) * 17], "life": 65})

        # Орбиталы (Эволюция в Огненный Вихрь на 3 слоях!)
        evolved_orb = self.orbital_layers >= 3
        self.orbital_angle += 0.09 if evolved_orb else 0.06
        orbital_balls = []
        for layer in range(1, self.orbital_layers + 1):
            radius = 65 + layer * 48
            count = layer + 1
            direction = 1 if layer % 2 == 1 else -1
            for k in range(count):
                ang = self.orbital_angle * direction + (k * math.pi * 2 / count)
                orbital_balls.append((self.player_pos[0] + math.cos(ang) * radius, self.player_pos[1] + math.sin(ang) * radius, evolved_orb))

        for b in self.bullets[:]:
            b["pos"][0] += b["vel"][0]; b["pos"][1] += b["vel"][1]; b["life"] -= 1
            if b["life"] <= 0 and b in self.bullets: self.bullets.remove(b); continue
            for br in self.barrels[:]:
                if math.hypot(br["pos"][0] - b["pos"][0], br["pos"][1] - b["pos"][1]) < 35:
                    self.barrels.remove(br)
                    if b in self.bullets: self.bullets.remove(b)
                    self.play_snd(self.snd_boom); self.spawn_particles(br["pos"][0], br["pos"][1], (1, 0.5, 0, 1), 35); self.shake = 18
                    for e in self.enemies[:]:
                        if math.hypot(e["pos"][0] - br["pos"][0], e["pos"][1] - br["pos"][1]) < 240: self.damage_enemy(e, 140)
                    break

        for eb in self.enemy_bullets[:]:
            eb["pos"][0] += eb["vel"][0]; eb["pos"][1] += eb["vel"][1]; eb["life"] -= 1
            if eb["life"] <= 0: self.enemy_bullets.remove(eb); continue
            if math.hypot(eb["pos"][0] - self.player_pos[0], eb["pos"][1] - self.player_pos[1]) < 24:
                self.enemy_bullets.remove(eb)
                if self.dash_timer <= 0:
                    self.hp -= 12; self.shake = 10
                    if self.hp <= 0: self.show_game_over(); return

        active_boss = None
        for e in self.enemies[:]:
            if e["type"] == "boss": active_boss = e
            e["pulse"] += 0.15
            dist_p = math.hypot(self.player_pos[0] - e["pos"][0], self.player_pos[1] - e["pos"][1])
            if dist_p > 2200: self.enemies.remove(e); continue
            a = math.atan2(self.player_pos[1] - e["pos"][1], self.player_pos[0] - e["pos"][0])
            if e["type"] == "shooter" and dist_p < 360:
                e["cd"] -= 1
                if e["cd"] <= 0:
                    e["cd"] = 130
                    self.enemy_bullets.append({"pos": list(e["pos"]), "vel": [math.cos(a) * 8, math.sin(a) * 8], "life": 90})
            else:
                e["pos"][0] += math.cos(a) * e["speed"]; e["pos"][1] += math.sin(a) * e["speed"]

            for b in self.bullets[:]:
                if math.hypot(e["pos"][0] - b["pos"][0], e["pos"][1] - b["pos"][1]) < e["rad"] + 12:
                    if b in self.bullets: self.bullets.remove(b)
                    self.damage_enemy(e, 15); break
            for ox_b, oy_b, evo in orbital_balls:
                if e in self.enemies and math.hypot(e["pos"][0] - ox_b, e["pos"][1] - oy_b) < e["rad"] + 16:
                    self.damage_enemy(e, 7.0 if evo else 3.5)
            if e in self.enemies and dist_p < e["rad"] + 18:
                if self.ram_damage and e["type"] == "runner":
                    self.damage_enemy(e, 999)
                elif self.dash_timer <= 0:
                    self.hp -= 0.8; self.shake = 5
                    if self.hp <= 0: self.show_game_over(); return

        for g in self.gems[:]:
            d = math.hypot(self.player_pos[0] - g["pos"][0], self.player_pos[1] - g["pos"][1])
            if d < self.magnet_radius:
                a = math.atan2(self.player_pos[1] - g["pos"][1], self.player_pos[0] - g["pos"][0])
                g["pos"][0] += math.cos(a) * 13; g["pos"][1] += math.sin(a) * 13
            if d < 30:
                self.score += g["val"]; self.xp += g["val"]; self.gems.remove(g)
                if self.score > self.best_score: self.best_score = self.score
                if self.xp >= self.xp_next:
                    self.xp -= self.xp_next; self.xp_next = int(self.xp_next * 1.45); self.level += 1
                    self.show_perks()

        for p in self.particles[:]:
            p["pos"][0] += p["vel"][0]; p["pos"][1] += p["vel"][1]
            p["vel"][0] *= 0.91; p["vel"][1] *= 0.91; p["life"] -= 1
            if p["life"] <= 0: self.particles.remove(p)

        self.ui_label.text = f"LVL {self.level} | HP {int(self.hp)} | x{max(1, self.combo // 5)} | {self.score} (BEST {self.best_score})"
        self.draw(orbital_balls, active_boss)

    def draw(self, orbital_balls, active_boss):
        w, h = Window.width, Window.height
        ox = random.uniform(-self.shake, self.shake) if self.shake > 0 else 0
        oy = random.uniform(-self.shake, self.shake) if self.shake > 0 else 0
        if self.shake > 0: self.shake -= 1
        cam_x, cam_y = self.player_pos[0] - w / 2 - ox, self.player_pos[1] - h / 2 - oy

        self.canvas.before.clear()
        with self.canvas.before:
            Color(0.4, 0.5, 0.8, 0.35)
            for sx, sy, sr in self.stars: Ellipse(pos=((sx - cam_x * 0.3) % w, (sy - cam_y * 0.3) % h), size=(sr, sr))
            Color(0.08, 0.12, 0.22, 1)
            for x in range(int(-(cam_x % 100)), int(w + 100), 100): Line(points=[x, 0, x, h], width=1.2)
            for y in range(int(-(cam_y % 100)), int(h + 100), 100): Line(points=[0, y, w, y], width=1.2)

            for bh in self.black_holes:
                bx, by = bh["pos"][0] - cam_x, bh["pos"][1] - cam_y
                Color(0.5, 0.1, 1, 0.25); Ellipse(pos=(bx - 75, by - 75), size=(150, 150))
                Color(0.05, 0, 0.1, 1); Ellipse(pos=(bx - 28, by - 28), size=(56, 56))
                Color(0.8, 0.4, 1, 0.8); Line(circle=(bx, by, 30), width=2)

            for br in self.barrels:
                bx, by = br["pos"][0] - cam_x, br["pos"][1] - cam_y
                Color(1, 0.45, 0, 0.3); Ellipse(pos=(bx - 28, by - 28), size=(56, 56))
                Color(1, 0.55, 0, 1); Ellipse(pos=(bx - 16, by - 16), size=(32, 32))
            for g in self.gems:
                gx, gy = g["pos"][0] - cam_x, g["pos"][1] - cam_y
                Color(0.3, 0.9, 1, 1); Ellipse(pos=(gx - 6, gy - 6), size=(12, 12))
            for p in self.particles:
                px, py = p["pos"][0] - cam_x, p["pos"][1] - cam_y
                r = max(2, p["life"] / 3.8); Color(*p["color"]); Ellipse(pos=(px - r, py - r), size=(r * 2, r * 2))
            for b in self.bullets:
                bx, by = b["pos"][0] - cam_x, b["pos"][1] - cam_y
                Color(1, 0.9, 0.2, 1); Ellipse(pos=(bx - 7, by - 7), size=(14, 14))
            for eb in self.enemy_bullets:
                bx, by = eb["pos"][0] - cam_x, eb["pos"][1] - cam_y
                Color(1, 0.1, 0.2, 1); Ellipse(pos=(bx - 9, by - 9), size=(18, 18))
            for l in self.lightnings:
                x1, y1 = l["p1"][0] - cam_x, l["p1"][1] - cam_y; x2, y2 = l["p2"][0] - cam_x, l["p2"][1] - cam_y
                mx, my = (x1 + x2) / 2 + random.uniform(-25, 25), (y1 + y2) / 2 + random.uniform(-25, 25)
                Color(0.4, 0.9, 1, l["life"] / 10.0); Line(points=[x1, y1, mx, my, x2, y2], width=3)
            for e in self.enemies:
                ex, ey = e["pos"][0] - cam_x, e["pos"][1] - cam_y
                pr = e["rad"] + math.sin(e["pulse"]) * 2.5
                col = (0.8, 0.1, 1, 1) if e["type"] == "boss" else ((1, 0.4, 0.1, 1) if e["type"] == "tank" else ((1, 0.9, 0.1, 1) if e["type"] == "shooter" else (1, 0.15, 0.45, 1)))
                Color(col[0], col[1], col[2], 0.25); Ellipse(pos=(ex - pr * 1.4, ey - pr * 1.4), size=(pr * 2.8, pr * 2.8))
                Color(*col); Ellipse(pos=(ex - pr, ey - pr), size=(pr * 2, pr * 2))

            px, py = self.player_pos[0] - cam_x, self.player_pos[1] - cam_y
            for layer in range(1, self.orbital_layers + 1):
                Color(1, 0.6, 0.1, 0.2) if self.orbital_layers >= 3 else Color(0, 0.9, 1, 0.15)
                Line(circle=(px, py, 65 + layer * 48), width=1.2)
            for obx, oby, evo in orbital_balls:
                sx, sy = obx - cam_x, oby - cam_y
                Color(1, 0.5, 0, 0.4) if evo else Color(0, 1, 1, 0.35); Ellipse(pos=(sx - 20, sy - 20), size=(40, 40))
                Color(1, 0.9, 0.5, 1) if evo else Color(0.7, 1, 1, 1); Ellipse(pos=(sx - 11, sy - 11), size=(22, 22))

            pc = self.player_color
            for i, pos in enumerate(self.trail):
                tx, ty = pos[0] - cam_x, pos[1] - cam_y
                Color(pc[0], pc[1], pc[2], (i / len(self.trail)) * 0.35); Ellipse(pos=(tx - 15, ty - 15), size=(30, 30))
            Color(pc[0], pc[1], pc[2], 0.25); Ellipse(pos=(px - 36, py - 36), size=(72, 72))
            Color(0.9, 1, 0.95, 1); Ellipse(pos=(px - 20, py - 20), size=(40, 40))

            Color(0.2, 0.2, 0.2, 0.8); Rectangle(pos=(25, h - 25), size=(w - 50, 8))
            Color(0, 0.85, 1, 1); Rectangle(pos=(25, h - 25), size=((w - 50) * (self.xp / self.xp_next), 8))
            Color(0.3, 0.1, 0.1, 0.8); Rectangle(pos=(25, h - 38), size=(w - 50, 8))
            Color(0.1, 1, 0.4, 1); Rectangle(pos=(25, h - 38), size=((w - 50) * max(0, self.hp / self.max_hp), 8))
            if active_boss:
                Color(0.3, 0, 0, 0.9); Rectangle(pos=(25, h - 82), size=(w - 50, 10))
                Color(0.9, 0.1, 1, 1); Rectangle(pos=(25, h - 82), size=((w - 50) * max(0, active_boss["hp"] / active_boss["max_hp"]), 10))

            if self.touch_active:
                Color(pc[0], pc[1], pc[2], 0.25); Line(circle=(self.touch_start[0], self.touch_start[1], 90), width=2)
                Color(pc[0], pc[1], pc[2], 0.5); Ellipse(pos=(self.touch_start[0] + self.move_vec[0] * 90 - 30, self.touch_start[1] + self.move_vec[1] * 90 - 30), size=(60, 60))


class NeonSwarmApp(App):
    def build(self): return NeonGame()


if __name__ == "__main__":
    NeonSwarmApp().run()
