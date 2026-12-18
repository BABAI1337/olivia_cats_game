# -*- coding: utf-8 -*-
"""
Оливия и сестрёнка спасают котиков v7
- Мама крупно выглядывает из большого окна пожарной машины (маска-окно + машет рукой)
- У котиков большие ушки, которые видны над головой
- Смена локаций каждые 5 уровней, бесконечные уровни
"""
from kivy.app import App
from kivy.uix.widget import Widget
from kivy.uix.label import Label
from kivy.uix.behaviors import ButtonBehavior
from kivy.core.window import Window
from kivy.core.audio import SoundLoader
from kivy.core.image import Image as CoreImage
from kivy.clock import Clock
from kivy.graphics import (Color, Rectangle, RoundedRectangle,
                           Ellipse, Line, Triangle,
                           PushMatrix, PopMatrix, Scale,
                           StencilPush, StencilUse, StencilUnUse, StencilPop)
from kivy.utils import platform
from random import randint, choice, random, uniform
import os, math

VW, VH = 450, 800

if platform not in ('android', 'ios'):
    Window.size = (VW, VH)

MOM_PHRASES = [
    "Молодцы, девочки!",
    "Я люблю вас!",
    "Вы мои героини!",
    "Ещё котик спасён!",
    "Так держать!",
    "Осторожно, котик!",
    "Какие вы умницы!",
]

class CuteButton(ButtonBehavior, Label):
    def __init__(self, bg_color=(0.95, 0.32, 0.32, 1),
                 pressed_color=(0.78, 0.20, 0.20, 1), **kwargs):
        super().__init__(**kwargs)
        self.bg_color = bg_color
        self.pressed_color = pressed_color
        self.bind(pos=self._redraw, size=self._redraw, state=self._redraw)

    def _redraw(self, *args):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(0, 0, 0, 0.28)
            RoundedRectangle(pos=(self.x, self.y - 6),
                             size=self.size, radius=[22])
            c = self.pressed_color if self.state == 'down' else self.bg_color
            Color(*c)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[22])
            Color(1, 1, 1, 0.28)
            RoundedRectangle(pos=(self.x + 8, self.y + self.height * 0.52),
                             size=(self.width - 16, self.height * 0.36),
                             radius=[16])
            Color(1, 1, 1, 0.95)
            Line(rounded_rectangle=(self.x, self.y, self.width, self.height, 22),
                 width=2.5)


class CharacterAnim:
    def __init__(self):
        self.jump_y = 0.0
        self.jump_vel = 0.0
        self.squash = 0.0
        self.state = 'idle'
        self.state_t = 0.0
        self.idle_t = random() * 10
        self.blink_timer = random() * 3
        self.blink_dur = 0.0

    # Ограничения вертикального движения: повторные поимки не должны
    # накапливать импульс до вылета персонажа за верхнюю границу карты.
    MAX_JUMP_VELOCITY = 390.0
    MAX_JUMP_HEIGHT = 105.0

    def jump(self, power=430):
        # Новый импульс заменяет предыдущий, но никогда не превышает лимит.
        self.jump_vel = min(float(power), self.MAX_JUMP_VELOCITY)
        self.state = 'happy'
        self.state_t = 0.45

    def jump_big(self):
        self.jump_vel = self.MAX_JUMP_VELOCITY
        self.state = 'excited'
        self.state_t = 0.7

    def sad(self):
        self.state = 'sad'
        self.state_t = 0.65

    def update(self, dt):
        if self.jump_y > 0 or self.jump_vel > 0:
            self.jump_y += self.jump_vel * dt
            self.jump_vel -= 1500 * dt

            # При достижении предельной высоты героиня начинает опускаться
            # под действием гравитации, а не зависает у верхней границы.
            if self.jump_y >= self.MAX_JUMP_HEIGHT:
                self.jump_y = self.MAX_JUMP_HEIGHT
                self.jump_vel = min(self.jump_vel, 0.0)

            if self.jump_y <= 0:
                self.jump_y = 0
                self.jump_vel = 0

        if self.state == 'happy' and self.state_t > 0:
            target = 0.25
        elif self.state == 'excited' and self.state_t > 0:
            target = 0.32
        elif self.state == 'sad' and self.state_t > 0:
            target = -0.2
        else:
            target = 0
        self.squash += (target - self.squash) * min(1, dt * 14)

        if self.state_t > 0:
            self.state_t -= dt
            if self.state_t <= 0:
                self.state = 'idle'

        self.idle_t += dt
        self.blink_timer -= dt
        if self.blink_timer <= 0:
            self.blink_timer = 2.8 + random() * 3.5
            self.blink_dur = 0.12
        if self.blink_dur > 0:
            self.blink_dur -= dt

    def get_scale(self):
        sy = 1 - self.squash * 0.35
        sx = 1 + self.squash * 0.25
        if self.blink_dur > 0 and self.state == 'idle':
            sy *= 0.95
        return sx, sy

    def get_y_offset(self):
        bob = 3.5 * math.sin(self.idle_t * 4.5) if self.state == 'idle' else 0
        return self.jump_y + bob


class Particle:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y
        self.vx = uniform(-130, 130)
        self.vy = uniform(240, 440)
        self.life = 0.75
        self.max_life = 0.75
        self.color = color

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy -= 650 * dt
        self.life -= dt
        return self.life > 0


class Game(Widget):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.textures = {}
        self.tex_aspect = {}
        self.sounds = {}
        self.music = None
        self.music_track = None
        self.music_volume = 0.25
        self._load_assets()

        self.state = 'start'
        self.score = 0
        self.lives = 3
        self.level = 1
        self.caught_in_level = 0
        self.cats_per_level = 8
        self.caught_total = 0

        self.cats = []
        self.particles = []
        self.spawn_timer = 0.0
        self.spawn_interval = 1.45
        self.fall_speed_base = 135

        self.olivia_x = VW * 0.68
        self.olivia_y = 115
        self.olivia_anim = CharacterAnim()
        self.sister_x = VW * 0.48
        self.sister_y = 105
        self.sister_anim = CharacterAnim()

        self.flash_t = 0.0
        self.flash_color = (1, 1, 1)
        self.level_banner_t = 0.0
        self.level_banner_text = ""

        # Мама в машине
        self.mom_bubble_t = 0.0
        self.mom_bubble_text = ""
        self.mom_voice_cooldown = 0.0
        self.mom_truck_x = 8
        self.mom_truck_y = 10

        # UI
        self.score_label = Label(
            text="", font_size='18sp', bold=True,
            color=(1, 1, 1, 1), halign='left', valign='top',
            outline_width=2.5, outline_color=(0.12, 0.08, 0.18, 1)
        )
        self.score_label.opacity = 0
        self.add_widget(self.score_label)

        self.message_label = Label(
            text="Оливия и сестрёнка\nспасают котиков",
            font_size='26sp', bold=True,
            color=(1, 1, 1, 1), halign='center', valign='middle',
            outline_width=3, outline_color=(0.32, 0.10, 0.25, 1)
        )
        self.add_widget(self.message_label)

        self.sub_label = Label(
            text="Помоги им поймать всех котиков из горящего дома!",
            font_size='14sp', bold=True,
            color=(1, 0.98, 0.85, 1), halign='center', valign='middle',
            outline_width=2, outline_color=(0.12, 0.08, 0.18, 1)
        )
        self.add_widget(self.sub_label)

        self.level_label = Label(
            text="", font_size='23sp', bold=True,
            color=(1, 0.92, 0.3, 1), halign='center', valign='middle',
            outline_width=3, outline_color=(0.15, 0.06, 0.22, 1)
        )
        self.level_label.opacity = 0
        self.add_widget(self.level_label)

        self.mom_label = Label(
            text="", font_size='14sp', bold=True,
            color=(0.25, 0.12, 0.18, 1), halign='center', valign='middle',
        )
        self.mom_label.opacity = 0
        self.add_widget(self.mom_label)

        self.play_btn = CuteButton(
            text="ИГРАТЬ",
            font_size='23sp', bold=True,
            color=(1, 1, 1, 1),
            outline_width=2, outline_color=(0.42, 0.10, 0.08, 1)
        )
        self.play_btn.bind(on_release=self._on_play_pressed)
        self.add_widget(self.play_btn)

        self.bind(size=self._layout, pos=self._layout)
        self._layout()
        self._update_labels()

        Clock.schedule_interval(self._tick, 1 / 60)
        self._play_music('menu')

    def _layout(self, *a):
        w, h = self.size
        if w <= 0 or h <= 0:
            return

        self.score_label.pos = (w * 0.04, h * 0.90)
        self.score_label.size = (w * 0.55, h * 0.10)
        self.score_label.text_size = self.score_label.size

        self.message_label.pos = (0, h * 0.83)
        self.message_label.size = (w, h * 0.14)
        self.message_label.text_size = self.message_label.size

        self.sub_label.pos = (w * 0.05, h * 0.76)
        self.sub_label.size = (w * 0.90, h * 0.06)
        self.sub_label.text_size = self.sub_label.size

        self.level_label.pos = (0, h * 0.50)
        self.level_label.size = (w, h * 0.12)
        self.level_label.text_size = self.level_label.size

        # Облачко мамы над машиной
        self.mom_label.pos = (w * 0.015, h * 0.225)
        self.mom_label.size = (w * 0.52, h * 0.08)
        self.mom_label.text_size = self.mom_label.size

        bw, bh = w * 0.54, h * 0.085
        self.play_btn.size = (bw, bh)
        self.play_btn.pos = ((w - bw) / 2, h * 0.45)

    def _load_assets(self):
        names = [
            'olivia', 'olivia_happy', 'olivia_sad', 'olivia_excited',
            'sister', 'sister_happy', 'sister_sad', 'sister_excited',
            'mom', 'mom_happy', 'mom_cheer',
            'firetruck',
            'cat_orange', 'cat_gray', 'cat_black', 'cat_white', 'cat_gold',
            'house', 'background'
        ]
        for name in names:
            for ext in ('.png', '.jpg'):
                path = f"assets/{name}{ext}"
                if os.path.exists(path):
                    try:
                        tex = CoreImage(path).texture
                        self.textures[name] = tex
                        aspect = tex.width / tex.height if tex.height else 1
                        self.tex_aspect[name] = aspect
                        break
                    except Exception as e:
                        print(f"Ошибка {path}: {e}")

        for name in ['meow', 'catch', 'miss', 'gameover', 'start',
                     'bonus', 'mom_cheer', 'levelup', 'location', 'button']:
            for ext in ('.wav', '.ogg', '.mp3'):
                path = f"assets/{name}{ext}"
                if os.path.exists(path):
                    try:
                        snd = SoundLoader.load(path)
                        if snd:
                            self.sounds[name] = snd
                            break
                    except Exception:
                        pass

    def _play_music(self, track):
        # Включает зацикленную фоновую дорожку из assets/music.
        if self.music_track == track and self.music:
            return

        self._stop_music()
        for ext in ('.mp3', '.ogg', '.wav'):
            path = f"assets/music/{track}{ext}"
            if not os.path.exists(path):
                continue
            try:
                music = SoundLoader.load(path)
                if music:
                    music.loop = True
                    music.volume = self.music_volume
                    music.play()
                    self.music = music
                    self.music_track = track
                    return
            except Exception as e:
                print(f"Не удалось загрузить музыку {path}: {e}")

        print(f"Фоновая музыка не найдена: assets/music/{track}.mp3/.ogg/.wav")

    def _stop_music(self):
        if self.music:
            try:
                self.music.stop()
            except Exception:
                pass
        self.music = None
        self.music_track = None

    def set_music_volume(self, value):
        # Громкость музыки: число от 0.0 до 1.0.
        self.music_volume = max(0.0, min(1.0, float(value)))
        if self.music:
            self.music.volume = self.music_volume

    def pause_music(self):
        if self.music:
            try:
                self.music.stop()
            except Exception:
                pass

    def resume_music(self):
        if self.music and self.state in ('start', 'playing', 'gameover'):
            try:
                self.music.play()
            except Exception:
                pass

    def _play(self, name):
        snd = self.sounds.get(name)
        if snd:
            try:
                snd.play()
            except Exception:
                pass

    def _mom_say(self, text=None, play_sound=True, force=False):
        # Обычные комментарии мамы звучат не чаще одного раза в 12 секунд.
        # Важные реплики при старте и окончании игры не блокируются.
        if not force and self.mom_voice_cooldown > 0:
            return
        if text is None:
            text = choice(MOM_PHRASES)
        if text == self.mom_bubble_text and self.mom_bubble_t > 0 and not force:
            return
        self.mom_voice_cooldown = 12.0
        self.mom_bubble_text = text
        self.mom_label.text = text
        self.mom_bubble_t = 2.4
        self.mom_label.opacity = 1
        if play_sound:
            self._play('mom_cheer')

    def _on_play_pressed(self, *a):
        self._play('button')
        self.start_game()

    def start_game(self):
        self._play_music('gameplay')
        self.state = 'playing'
        self.score = 0
        self.lives = 3
        self.level = 1
        self.caught_in_level = 0
        self.caught_total = 0
        self.cats = []
        self.particles = []
        self.spawn_timer = 0.0
        self.spawn_interval = 1.45
        self.fall_speed_base = 135
        self.level_banner_t = 0.0

        self.olivia_x = VW * 0.68
        self.sister_x = VW * 0.48
        self.olivia_anim = CharacterAnim()
        self.sister_anim = CharacterAnim()

        self.message_label.text = ""
        self.sub_label.text = ""
        self.level_label.opacity = 0
        self.play_btn.opacity = 0
        self.play_btn.disabled = True
        self.score_label.opacity = 1

        self._update_labels()
        self.olivia_anim.jump_big()
        self.sister_anim.jump_big()
        self.mom_voice_cooldown = 0.0
        self._mom_say("Вперёд, девочки! Спасайте котиков!", force=True)
        self._play('start')

    def _game_over(self):
        self._play_music('menu')
        self.state = 'gameover'
        self._play('gameover')
        self.message_label.text = "Игра окончена!"
        self.sub_label.text = (
            f"Спасено котиков: {self.score}   •   Уровень: {self.level}"
        )
        self.play_btn.text = "ИГРАТЬ СНОВА"
        self.play_btn.opacity = 1
        self.play_btn.disabled = False
        self._mom_say("Не расстраивайтесь, вы молодцы!", force=True)

    def _update_labels(self):
        self.score_label.text = (
            f"Котики: {self.score}\n"
            f"Уровень {self.level} ({self.caught_in_level}/{self.cats_per_level})"
        )

    def _zone_index(self):
        return ((self.level - 1) // 5) % 4

    def _tick(self, dt):
        if self.state == 'playing':
            self._update_playing(dt)
        self.olivia_anim.update(dt)
        self.sister_anim.update(dt)
        self.particles = [p for p in self.particles if p.update(dt)]
        if self.flash_t > 0:
            self.flash_t -= dt

        if self.level_banner_t > 0:
            self.level_banner_t -= dt
            self.level_label.text = self.level_banner_text
            self.level_label.opacity = min(1.0, self.level_banner_t * 2.2)
        else:
            self.level_label.opacity = 0

        self.mom_voice_cooldown = max(0.0, self.mom_voice_cooldown - dt)
        if self.mom_bubble_t > 0:
            self.mom_bubble_t -= dt
            self.mom_label.opacity = min(1.0, self.mom_bubble_t * 3.5)
            if self.mom_bubble_t <= 0:
                self.mom_label.opacity = 0

        self._render()

    def _update_playing(self, dt):
        self.spawn_timer += dt
        if self.spawn_timer >= self.spawn_interval:
            self.spawn_timer = 0.0
            self.spawn_cat()
            if self.level >= 2 and random() < min(0.45, 0.10 * self.level):
                self.spawn_cat()

        # Девочки бегают правее машины
        target = max(65, min(VW - 45, self.olivia_x - 75))
        self.sister_x += (target - self.sister_x) * min(1, dt * 7.5)

        for cat in self.cats[:]:
            # Котики вылетают из окон/двери горящего дома по дуге,
            # затем естественно опускаются к девочкам.
            cat['x'] += cat.get('vx', 0.0) * dt
            cat['y'] += cat['vy'] * dt
            cat['vy'] -= cat.get('gravity', 620.0) * dt
            cat['x'] += math.sin(cat['wobble'] + Clock.get_boottime() * 5) * 10 * dt
            cat['x'] = max(35, min(VW - 35, cat['x']))

            olivia_catch = (abs(cat['x'] - self.olivia_x) < 58 and
                            abs(cat['y'] - self.olivia_y) < 82)
            sister_catch = (abs(cat['x'] - self.sister_x) < 48 and
                            abs(cat['y'] - self.sister_y) < 68)

            if olivia_catch or sister_catch:
                self.cats.remove(cat)
                pts = 3 if cat['is_gold'] else 1
                self.score += pts
                self.caught_total += 1
                self.caught_in_level += 1

                self.flash_t = 0.12
                self.flash_color = (1, 0.92, 0.45) if cat['is_gold'] else (0.7, 1, 0.75)

                if olivia_catch:
                    if cat['is_gold']:
                        self.olivia_anim.jump_big()
                    else:
                        self.olivia_anim.jump(430)
                    self.sister_anim.jump(340)
                else:
                    if cat['is_gold']:
                        self.sister_anim.jump_big()
                    else:
                        self.sister_anim.jump(430)
                    self.olivia_anim.jump(340)

                self._spawn_particles(cat['x'], cat['y'], gold=cat['is_gold'])
                self._play('bonus' if cat['is_gold'] else 'catch')
                self._play('meow')

                if cat['is_gold']:
                    self._mom_say("Золотой котик! Ура!")
                elif self.caught_total % 4 == 0:
                    self._mom_say()

                if self.caught_in_level >= self.cats_per_level:
                    self._level_up()

            elif cat['y'] < 25:
                self.cats.remove(cat)
                self.lives -= 1
                self.flash_t = 0.25
                self.flash_color = (1, 0.35, 0.35)
                self.olivia_anim.sad()
                self._play('miss')

                if self.lives <= 0:
                    self._game_over()
                    return

        self._update_labels()

    def _level_up(self):
        self.level += 1
        self.caught_in_level = 0

        eff_level = min(self.level, 16)
        self.spawn_interval = max(0.52, 1.50 - eff_level * 0.07)
        self.fall_speed_base = 130 + eff_level * 22
        self.cats_per_level = 8 + min(4, (self.level - 1) // 4)

        # Показываем только номер уровня: отдельные названия локаций
        # не отображаются, пока для них нет подтверждённой смены фона.
        self.level_banner_text = f"УРОВЕНЬ {self.level}!"
        self.level_banner_t = 1.5
        self._mom_say()

        self.olivia_anim.jump_big()
        self.sister_anim.jump_big()
        self._play('levelup')
        self._update_labels()

    def _spawn_particles(self, x, y, gold=False):
        n = 12 if gold else 7
        palette = (
            [(1, 0.85, 0.2), (1, 0.95, 0.55), (1, 0.7, 0.1)] if gold
            else [(1, 0.45, 0.65), (1, 0.65, 0.82), (1, 0.55, 0.45)]
        )
        for _ in range(n):
            self.particles.append(Particle(x, y, choice(palette)))

    def spawn_cat(self):
        # Точки выхода соответствуют двери, окнам и нижней части крыши
        # центрального дома на новой фоновой иллюстрации.
        exits = [
            (145, 365),   # левое окно
            (225, 390),   # центральное окно / крыша
            (305, 365),   # правое окно
            (225, 315),   # дверной проём
            (185, 455),   # край крыши
            (265, 455),   # край крыши
        ]
        x, y = choice(exits)
        x += randint(-8, 8)
        y += randint(-10, 10)
        is_gold = random() < 0.11
        cat_type = 'cat_gold' if is_gold else choice(
            ['cat_orange', 'cat_gray', 'cat_black', 'cat_white']
        )
        # Начальный импульс направлен вверх и немного в сторону:
        # котик явно выпрыгивает из дома, а затем падает по дуге.
        launch_vy = uniform(285, 365)
        launch_vx = uniform(-75, 75)
        self.cats.append({
            'x': x, 'y': y, 'vx': launch_vx, 'vy': launch_vy,
            'gravity': uniform(590, 660),
            'type': cat_type, 'is_gold': is_gold,
            'wobble': random() * 6.28,
            'size': choice([68, 74, 78]),
            'from_house': True,
        })

    def _sprite_variant(self, base, anim):
        if anim.state == 'happy' and anim.state_t > 0:
            if f"{base}_happy" in self.textures:
                return f"{base}_happy"
        elif anim.state == 'excited' and anim.state_t > 0:
            if f"{base}_excited" in self.textures:
                return f"{base}_excited"
            if f"{base}_happy" in self.textures:
                return f"{base}_happy"
        elif anim.state == 'sad' and anim.state_t > 0:
            if f"{base}_sad" in self.textures:
                return f"{base}_sad"
        return base

    # ---------- Отрисовка ----------
    def _render(self):
        self.canvas.before.clear()
        if self.width <= 0 or self.height <= 0:
            return

        sx = self.width / VW
        sy = self.height / VH

        with self.canvas.before:
            PushMatrix()
            Scale(sx, sy, 1)

            zone = self._zone_index()
            self._draw_background(zone)
            self._draw_house(zone)
            self._draw_firetruck_and_mom(zone)
            self._draw_mom_bubble()

            for cat in self.cats:
                self._draw_cat(cat)

            self._draw_shadow(self.sister_x, self.sister_y - 4, 30, 8)
            self._draw_shadow(self.olivia_x, self.olivia_y - 4, 40, 9)

            self._draw_character(self.sister_x, self.sister_y, 'sister',
                                 self.sister_anim, target_h=132)
            self._draw_character(self.olivia_x, self.olivia_y, 'olivia',
                                 self.olivia_anim, target_h=165)

            self._draw_particles()
            self._draw_level_banner()
            if self.state != 'start':
                self._draw_hearts()

            if self.flash_t > 0:
                fc = self.flash_color
                Color(fc[0], fc[1], fc[2], min(0.35, self.flash_t * 1.4))
                Rectangle(pos=(0, 0), size=(VW, VH))

            PopMatrix()

    def _draw_shadow(self, cx, cy, rx, ry):
        Color(0.1, 0.1, 0.18, 0.22)
        Ellipse(pos=(cx - rx, cy - ry), size=(rx * 2, ry * 2))

    def _draw_background(self, zone):
        if 'background' in self.textures:
            Color(1, 1, 1, 1)
            Rectangle(texture=self.textures['background'],
                      pos=(0, 0), size=(VW, VH))
            return

        t = Clock.get_boottime()

        palettes = [
            {
                'sky': [(0.48, 0.76, 0.98, 0.22), (0.58, 0.83, 0.99, 0.22),
                        (0.70, 0.89, 1.00, 0.20), (0.84, 0.94, 1.00, 0.18),
                        (0.98, 0.94, 0.88, 0.18)],
                'hills1': (0.58, 0.79, 0.52), 'hills2': (0.46, 0.72, 0.40),
                'lawn': (0.62, 0.84, 0.50), 'path': (0.93, 0.89, 0.72),
                'sun': (1, 0.92, 0.40), 'night': False, 'rainbow': False,
            },
            {
                'sky': [(0.35, 0.22, 0.52, 0.24), (0.62, 0.28, 0.52, 0.20),
                        (0.90, 0.42, 0.42, 0.20), (1.00, 0.65, 0.35, 0.20),
                        (1.00, 0.84, 0.52, 0.16)],
                'hills1': (0.55, 0.45, 0.38), 'hills2': (0.42, 0.34, 0.30),
                'lawn': (0.68, 0.56, 0.38), 'path': (0.96, 0.82, 0.62),
                'sun': (1, 0.58, 0.25), 'night': False, 'rainbow': False,
            },
            {
                'sky': [(0.06, 0.08, 0.22, 0.24), (0.10, 0.14, 0.34, 0.22),
                        (0.16, 0.22, 0.48, 0.22), (0.22, 0.30, 0.56, 0.18),
                        (0.30, 0.38, 0.60, 0.14)],
                'hills1': (0.16, 0.32, 0.34), 'hills2': (0.10, 0.22, 0.26),
                'lawn': (0.20, 0.42, 0.38), 'path': (0.42, 0.48, 0.58),
                'sun': (0.95, 0.96, 0.85), 'night': True, 'rainbow': False,
            },
            {
                'sky': [(0.55, 0.78, 0.95, 0.22), (0.78, 0.82, 0.96, 0.22),
                        (0.98, 0.80, 0.90, 0.22), (1.00, 0.88, 0.78, 0.18),
                        (1.00, 0.95, 0.80, 0.16)],
                'hills1': (0.62, 0.78, 0.66), 'hills2': (0.48, 0.68, 0.62),
                'lawn': (0.70, 0.88, 0.68), 'path': (1.00, 0.93, 0.82),
                'sun': (1, 0.95, 0.65), 'night': False, 'rainbow': True,
            },
        ]
        pal = palettes[zone]

        y_cursor = 0.0
        for r, g, b, hh in pal['sky']:
            Color(r, g, b)
            Rectangle(pos=(0, VH * y_cursor), size=(VW, VH * hh + 2))
            y_cursor += hh

        if pal['night']:
            Color(1, 0.98, 0.82, 0.95)
            Ellipse(pos=(VW - 120, VH - 165), size=(74, 74))
            Color(0.10, 0.14, 0.32, 1)
            Ellipse(pos=(VW - 98, VH - 150), size=(64, 64))
            for i in range(18):
                sx_ = (i * 73 + 25) % VW
                sy_ = VH - 60 - (i * 47) % 280
                tw = 0.6 + 0.4 * math.sin(t * 3 + i)
                Color(1, 1, 0.9, tw)
                r = 2.2 + (i % 2)
                Ellipse(pos=(sx_, sy_), size=(r, r))
        else:
            Color(1, 0.96, 0.70, 0.45)
            Ellipse(pos=(VW - 122, VH - 178), size=(108, 108))
            Color(*pal['sun'], 0.95)
            Ellipse(pos=(VW - 110, VH - 165), size=(82, 82))

        if pal['rainbow']:
            rainbow_cols = [(1, 0.3, 0.3), (1, 0.65, 0.2), (1, 0.95, 0.3),
                            (0.35, 0.85, 0.45), (0.35, 0.65, 1.0), (0.7, 0.4, 0.95)]
            for idx, col in enumerate(rainbow_cols):
                Color(*col, 0.35)
                rad = 220 - idx * 7
                Line(circle=(VW * 0.35, 430, rad), width=6, angle_start=30, angle_end=150)

        clouds = [
            (45, VH - 125, 1.0, 0.0),
            (275, VH - 205, 0.82, 1.7),
            (100, VH - 255, 0.68, 3.1),
            (335, VH - 95, 0.9, 4.4),
        ]
        for bx, by, sc, ph in clouds:
            cx = (bx + math.sin(t * 0.25 + ph) * 14) % (VW + 120) - 40
            self._draw_cloud(cx, by, sc, alpha=0.45 if pal['night'] else 0.9)

        Color(*pal['hills1'])
        Ellipse(pos=(-85, 195), size=(360, 235))
        Ellipse(pos=(165, 185), size=(410, 245))

        Color(*pal['hills2'])
        Ellipse(pos=(-145, 95), size=(450, 275))
        Ellipse(pos=(150, 85), size=(455, 280))

        Color(*pal['lawn'])
        Rectangle(pos=(0, 0), size=(VW, 190))

        Color(*pal['path'])
        Ellipse(pos=(110, 4), size=(330, 165))

        for gx, gy, r in [(22, 205, 26), (70, 198, 20),
                          (VW - 25, 205, 28), (VW - 76, 198, 21)]:
            Color(0.28, 0.60, 0.30)
            Ellipse(pos=(gx - r, gy - r * 0.7), size=(r * 2, r * 1.4))
            Color(0.36, 0.70, 0.36)
            Ellipse(pos=(gx - r * 0.7, gy - r * 0.4), size=(r * 1.4, r * 1.1))

    def _draw_cloud(self, x, y, sc, alpha=0.9):
        Color(1, 1, 1, alpha)
        Ellipse(pos=(x, y), size=(58 * sc, 38 * sc))
        Ellipse(pos=(x + 32 * sc, y + 10 * sc), size=(54 * sc, 42 * sc))
        Ellipse(pos=(x + 72 * sc, y + 2 * sc), size=(56 * sc, 34 * sc))
        Ellipse(pos=(x + 22 * sc, y - 6 * sc), size=(70 * sc, 30 * sc))

    def _draw_house(self, zone):
        # На фоновой иллюстрации дом уже нарисован. Добавляем поверх него
        # отдельный процедурный слой живого пламени, искр и дыма.
        if 'background' in self.textures:
            self._draw_house_fire_overlay()
            return
        if 'house' in self.textures:
            Color(1, 1, 1, 1)
            tex = self.textures['house']
            aspect = self.tex_aspect['house']
            h = 280
            w = h * aspect
            Rectangle(texture=tex, pos=(VW / 2 - w / 2, 395), size=(w, h))
            return

        t = Clock.get_boottime()
        hx = VW / 2
        by = 395

        house_pal = [
            ((0.96, 0.78, 0.56), (0.82, 0.27, 0.22), (0.62, 0.18, 0.16)),
            ((0.95, 0.68, 0.52), (0.72, 0.22, 0.32), (0.52, 0.14, 0.22)),
            ((0.65, 0.62, 0.88), (0.35, 0.25, 0.60), (0.25, 0.16, 0.45)),
            ((0.98, 0.74, 0.82), (0.88, 0.38, 0.56), (0.68, 0.25, 0.42)),
        ]
        wall_c, roof_c, roof_dark = house_pal[zone]

        for i in range(4):
            phase = (t * 0.55 + i * 0.25) % 1.0
            sx = hx + 89 + math.sin(phase * 6 + i) * 14
            sy = by + 245 + phase * 105
            r = 13 + phase * 24
            alpha = (1 - phase) * 0.55
            Color(0.78, 0.78, 0.82, alpha)
            Ellipse(pos=(sx - r, sy - r), size=(r * 2, r * 2))

        Color(0.62, 0.32, 0.24)
        RoundedRectangle(pos=(hx + 70, by + 180), size=(36, 66), radius=[4])
        Color(0.48, 0.22, 0.18)
        RoundedRectangle(pos=(hx + 64, by + 240), size=(48, 14), radius=[4])

        Color(wall_c[0] * 0.8, wall_c[1] * 0.8, wall_c[2] * 0.8)
        RoundedRectangle(pos=(hx - 143, by - 4), size=(286, 168), radius=[12])
        Color(*wall_c)
        RoundedRectangle(pos=(hx - 135, by), size=(270, 160), radius=[10])

        Color(0.68, 0.43, 0.24)
        Rectangle(pos=(hx - 135, by + 144), size=(270, 10))
        Rectangle(pos=(hx - 135, by), size=(270, 10))
        Rectangle(pos=(hx - 95, by), size=(9, 150))
        Rectangle(pos=(hx + 86, by), size=(9, 150))

        Color(*roof_dark)
        Triangle(points=[hx - 168, by + 154,
                         hx + 168, by + 154,
                         hx, by + 252])
        Color(*roof_c)
        Triangle(points=[hx - 152, by + 158,
                         hx + 152, by + 158,
                         hx, by + 244])
        Color(roof_dark[0], roof_dark[1], roof_dark[2], 0.6)
        for i in range(4):
            yy = by + 168 + i * 16
            half = 132 - i * 30
            Line(points=[hx - half, yy, hx + half, yy], width=2)

        win_xs = [hx - 108, hx - 24, hx + 60]
        for wx in win_xs:
            Color(1, 0.78, 0.32, 0.60)
            RoundedRectangle(pos=(wx - 6, by + 70), size=(64, 72), radius=[8])
            Color(0.98, 0.92, 0.80)
            RoundedRectangle(pos=(wx, by + 76), size=(52, 60), radius=[6])
            Color(0.22, 0.15, 0.22 if zone != 2 else 0.15)
            RoundedRectangle(pos=(wx + 5, by + 81), size=(42, 50), radius=[4])
            Color(0.98, 0.92, 0.80)
            Rectangle(pos=(wx + 24, by + 81), size=(4, 50))
            Rectangle(pos=(wx + 5, by + 104), size=(42, 4))
            Color(0.88, 0.78, 0.62)
            RoundedRectangle(pos=(wx - 4, by + 68), size=(60, 9), radius=[3])

        Color(0.55, 0.30, 0.16)
        RoundedRectangle(pos=(hx - 28, by), size=(56, 90),
                         radius=[26, 26, 0, 0])
        Color(0.74, 0.44, 0.23)
        RoundedRectangle(pos=(hx - 22, by), size=(44, 84),
                         radius=[22, 22, 0, 0])
        Color(1, 0.85, 0.35)
        Ellipse(pos=(hx + 10, by + 36), size=(9, 9))

        self._draw_flame(hx - 140, by + 146, 50, t, 0.0)
        self._draw_flame(hx + 132, by + 146, 52, t, 1.3)
        self._draw_flame(hx - 70, by + 184, 44, t, 2.1)
        self._draw_flame(hx + 55, by + 188, 48, t, 0.7)
        self._draw_flame(hx - 4, by + 216, 40, t, 1.8)
        self._draw_flame(hx - 96, by + 114, 34, t, 2.7)
        self._draw_flame(hx - 12, by + 114, 32, t, 0.4)
        self._draw_flame(hx + 72, by + 114, 34, t, 2.2)

    def _draw_house_fire_overlay(self):
        """Анимированный слой пламени поверх нарисованного на фоне дома."""
        t = Clock.get_boottime()
        # Дом расположен по центру фоновой сцены. Точки охватывают крышу,
        # окна и дверной проём, не закрывая полностью силуэт здания.
        flame_points = [
            (112, 390, 24, 0.1), (145, 420, 29, 1.2),
            (180, 445, 25, 2.0), (218, 462, 32, 0.6),
            (258, 448, 28, 1.7), (298, 425, 30, 2.5),
            (338, 395, 24, 0.9),
            (126, 330, 20, 2.1), (178, 318, 24, 0.4),
            (225, 325, 22, 1.5), (278, 320, 24, 2.8),
            (324, 335, 20, 0.8),
        ]
        # Пульсирующее оранжевое свечение на фасаде.
        glow = 0.10 + 0.045 * (0.5 + 0.5 * math.sin(t * 5.2))
        Color(1.0, 0.34, 0.06, glow)
        Ellipse(pos=(91, 292), size=(268, 205))

        for x, y, size, phase in flame_points:
            self._draw_flame(x + math.sin(t * 3.2 + phase) * 2.5,
                             y, size * (0.88 + 0.12 * math.sin(t * 6 + phase)),
                             t, phase)

        # Искры поднимаются от крыши и окон по непрерывным циклам.
        for i in range(18):
            phase = (t * (0.32 + (i % 5) * 0.035) + i / 18.0) % 1.0
            x0 = 112 + (i * 37) % 226
            x = x0 + math.sin(t * 2.8 + i * 1.7) * (4 + (i % 3) * 2)
            y = 310 + phase * 205
            r = 1.4 + (i % 3) * 0.55
            alpha = 0.85 * (1.0 - phase)
            Color(1.0, 0.72 + (i % 2) * 0.16, 0.18, alpha)
            Ellipse(pos=(x, y), size=(r * 2, r * 2))

        # Лёгкие полупрозрачные клубы дыма над крышей.
        for i in range(5):
            phase = (t * 0.12 + i * 0.19) % 1.0
            x = 183 + i * 19 + math.sin(t * 0.8 + i) * 8
            y = 505 + phase * 85
            r = 13 + phase * 17
            Color(0.25, 0.27, 0.34, 0.12 * (1.0 - phase))
            Ellipse(pos=(x - r, y - r), size=(r * 2, r * 2))

    def _draw_flame(self, cx, cy, size, t, phase):
        f1 = math.sin(t * 9 + phase) * 0.16 + 1
        f2 = math.cos(t * 7 + phase * 1.7) * 0.14 + 1
        w = size * 0.62 * f2
        h = size * 1.18 * f1

        Color(0.96, 0.28, 0.10, 0.92)
        Ellipse(pos=(cx - w / 2, cy), size=(w, h * 0.75))
        Triangle(points=[cx - w * 0.42, cy + h * 0.35,
                         cx + w * 0.42, cy + h * 0.35,
                         cx + math.sin(t * 8 + phase) * 8, cy + h])

        w2 = w * 0.72
        h2 = h * 0.82
        Color(1.0, 0.58, 0.08, 0.95)
        Ellipse(pos=(cx - w2 / 2, cy + h * 0.05), size=(w2, h2 * 0.72))
        Triangle(points=[cx - w2 * 0.4, cy + h * 0.38,
                         cx + w2 * 0.4, cy + h * 0.38,
                         cx + math.cos(t * 10 + phase) * 6, cy + h * 0.95])

        w3 = w * 0.42
        h3 = h * 0.52
        Color(1.0, 0.90, 0.32, 0.95)
        Ellipse(pos=(cx - w3 / 2, cy + h * 0.12), size=(w3, h3))

    # ---------- Пожарная машина и мама в окне ----------
    def _draw_firetruck_and_mom(self, zone):
        t = Clock.get_boottime()
        tx, ty = self.mom_truck_x, self.mom_truck_y
        tw, th = 172, 142

        truck_colors = [
            ((0.90, 0.18, 0.18), (0.72, 0.10, 0.10)),
            ((0.95, 0.60, 0.12), (0.76, 0.42, 0.05)),
            ((0.22, 0.42, 0.82), (0.14, 0.28, 0.62)),
            ((0.18, 0.72, 0.72), (0.10, 0.52, 0.55)),
        ]
        body_c, body_dark = truck_colors[zone]

        # Тень
        Color(0.1, 0.1, 0.15, 0.25)
        Ellipse(pos=(tx + 8, ty), size=(tw - 10, 22))

        # Задний кузов (слева)
        Color(*body_dark)
        RoundedRectangle(pos=(tx, ty + 26), size=(98, 68), radius=[14])
        Color(*body_c)
        RoundedRectangle(pos=(tx + 3, ty + 29), size=(92, 62), radius=[12])

        # Белые полосы и лестница
        Color(1, 0.95, 0.7, 0.9)
        Rectangle(pos=(tx + 6, ty + 52), size=(86, 6))
        Color(0.82, 0.84, 0.88)
        Line(points=[tx + 8, ty + 86, tx + 88, ty + 86], width=4)
        Line(points=[tx + 12, ty + 78, tx + 84, ty + 78], width=3)

        # Детализация кузова: отдельные отсеки оборудования, ручки,
        # заклёпки и отражающая полоса в мультяшном стиле.
        Color(0.98, 0.98, 0.94, 0.92)
        Rectangle(pos=(tx + 7, ty + 35), size=(84, 5))
        Color(*body_dark)
        for compartment_x in (tx + 10, tx + 39, tx + 68):
            Line(points=[compartment_x, ty + 61, compartment_x, ty + 84], width=1.4)
            Color(1.0, 0.78, 0.30, 0.95)
            RoundedRectangle(pos=(compartment_x + 7, ty + 70), size=(8, 3), radius=[1])
            Color(*body_dark)
        Color(0.98, 0.98, 0.94, 0.75)
        for rivet_x in (tx + 8, tx + 90):
            for rivet_y in (ty + 39, ty + 88):
                Ellipse(pos=(rivet_x, rivet_y), size=(3, 3))

        # Кабина (справа) — выше и с большим окном
        Color(*body_dark)
        RoundedRectangle(pos=(tx + 86, ty + 28), size=(84, 102), radius=[14])
        Color(*body_c)
        RoundedRectangle(pos=(tx + 89, ty + 31), size=(78, 96), radius=[12])

        # Хромированная окантовка кабины и компактная спасательная лестница.
        Color(0.88, 0.91, 0.96, 0.95)
        Line(rounded_rectangle=(tx + 89, ty + 31, 78, 96, 12), width=1.5)
        Color(0.72, 0.78, 0.86, 0.95)
        Line(points=[tx + 12, ty + 100, tx + 80, ty + 100], width=2.2)
        Line(points=[tx + 16, ty + 105, tx + 76, ty + 105], width=2.2)
        for ladder_x in (tx + 22, tx + 36, tx + 50, tx + 64):
            Line(points=[ladder_x, ty + 98, ladder_x, ty + 107], width=1.4)

        # Большое окно кабины (тёмный проём)
        wx, wy, ww, wh = tx + 96, ty + 56, 64, 62
        Color(0.14, 0.18, 0.28)
        RoundedRectangle(pos=(wx, wy), size=(ww, wh), radius=[22])

        # Мама внутри окна с обрезкой по маске (Stencil)
        mom_h = 78
        mom_cx = wx + ww / 2
        mom_cy = wy + 4

        StencilPush()
        RoundedRectangle(pos=(wx, wy), size=(ww, wh), radius=[22])
        StencilUse()

        tex_name = 'mom_happy' if ('mom_happy' in self.textures) else 'mom'
        if tex_name in self.textures:
            Color(1, 1, 1, 1)
            tex = self.textures[tex_name]
            aspect = self.tex_aspect[tex_name]
            h = mom_h
            w = h * aspect
            Rectangle(texture=tex, pos=(mom_cx - w / 2, mom_cy),
                      size=(w, h))
        else:
            self._draw_mom_fallback(mom_cx, wy + 22, 44)

        StencilUnUse()
        RoundedRectangle(pos=(wx, wy), size=(ww, wh), radius=[22])
        StencilPop()

        # Рамка окна и опора-дверца снизу (мама «лежит/выглядывает» из окна)
        Color(0.98, 0.96, 0.92)
        Line(rounded_rectangle=(wx, wy, ww, wh, 22), width=3.5)

        # Дверца / подоконник кабины поверх нижней части окна
        Color(*body_dark)
        RoundedRectangle(pos=(tx + 88, ty + 40), size=(80, 18), radius=[8])
        Color(*body_c)
        RoundedRectangle(pos=(tx + 90, ty + 42), size=(76, 14), radius=[7])
        Color(1, 0.95, 0.7, 0.9)
        Rectangle(pos=(tx + 94, ty + 47), size=(66, 4))

        # Машущая рука мамы поверх окна
        wave = math.sin(t * 9) * 0.5
        ax = tx + 158
        ay = ty + 114
        Color(0.98, 0.84, 0.70)
        Line(points=[ax - 6, ay - 10, ax + 4, ay + 8 + wave * 4], width=6, cap='round')
        Ellipse(pos=(ax + 1, ay + 6 + wave * 4), size=(11, 11))

        # Мигалка на крыше
        blink = 0.5 + 0.5 * math.sin(t * 9)
        Color(0.3, 0.55, 1.0, 0.4 + 0.6 * blink)
        RoundedRectangle(pos=(tx + 104, ty + 128), size=(20, 10), radius=[4])
        Color(1, 0.25, 0.25, 1.1 - 0.6 * blink)
        RoundedRectangle(pos=(tx + 90, ty + 128), size=(15, 9), radius=[4])

        # Колёса
        for wx_ in (tx + 38, tx + 130):
            Color(0.14, 0.14, 0.18)
            Ellipse(pos=(wx_ - 19, ty), size=(38, 38))
            Color(0.72, 0.74, 0.78)
            Ellipse(pos=(wx_ - 9, ty + 10), size=(18, 18))
            Color(0.28, 0.30, 0.34)
            Ellipse(pos=(wx_ - 4, ty + 15), size=(8, 8))
            Color(0.92, 0.94, 0.98, 0.9)
            for a in range(4):
                ang = a * math.pi / 2 + t * 0.25
                px = wx_ + math.cos(ang) * 5 - 1
                py = ty + 19 + math.sin(ang) * 5 - 1
                Ellipse(pos=(px, py), size=(2, 2))

        # Фара
        Color(1, 0.95, 0.6)
        Ellipse(pos=(tx + tw - 10, ty + 42), size=(12, 12))
        # Передняя решётка, бампер и дополнительные отражатели.
        Color(0.78, 0.83, 0.89)
        RoundedRectangle(pos=(tx + 158, ty + 27), size=(13, 9), radius=[2])
        Color(0.22, 0.25, 0.30)
        for gy in (ty + 29, ty + 32, ty + 35):
            Line(points=[tx + 160, gy, tx + 169, gy], width=1)
        Color(0.98, 0.98, 0.82, 0.95)
        Ellipse(pos=(tx + 163, ty + 46), size=(7, 7))
        Color(1.0, 0.22, 0.12, 0.95)
        Ellipse(pos=(tx + 5, ty + 45), size=(6, 6))
        # Пульсирующее отражение маячков на крыше машины.
        pulse = 0.12 + 0.20 * (0.5 + 0.5 * math.sin(t * 9))
        Color(1.0, 0.12, 0.10, pulse)
        Ellipse(pos=(tx + 84, ty + 122), size=(30, 18))
        Color(0.12, 0.42, 1.0, pulse)
        Ellipse(pos=(tx + 101, ty + 122), size=(30, 18))

    def _draw_mom_fallback(self, cx, cy, target_h=44):
        s = target_h / 44.0
        Color(0.88, 0.22, 0.24)
        RoundedRectangle(pos=(cx - 18 * s, cy - 4 * s),
                         size=(36 * s, 20 * s), radius=[8])
        Color(0.98, 0.84, 0.70)
        Ellipse(pos=(cx - 13 * s, cy + 10 * s), size=(26 * s, 26 * s))
        Color(0.58, 0.38, 0.20)
        Ellipse(pos=(cx - 15 * s, cy + 24 * s), size=(30 * s, 18 * s))
        Color(0.15, 0.12, 0.12)
        Ellipse(pos=(cx - 6 * s, cy + 22 * s), size=(4 * s, 5 * s))
        Ellipse(pos=(cx + 2 * s, cy + 22 * s), size=(4 * s, 5 * s))
        Color(0.85, 0.32, 0.35)
        Line(points=[cx - 5 * s, cy + 16 * s, cx, cy + 14 * s,
                     cx + 5 * s, cy + 16 * s], width=2 * s)

    def _draw_mom_bubble(self):
        if self.mom_bubble_t <= 0:
            return
        alpha = min(1.0, self.mom_bubble_t * 3.0)
        bx, by, bw, bh = 10, 168, 212, 54
        Color(1, 1, 1, 0.94 * alpha)
        RoundedRectangle(pos=(bx, by), size=(bw, bh), radius=[16])
        Color(0.95, 0.35, 0.45, alpha)
        Line(rounded_rectangle=(bx, by, bw, bh, 16), width=2.5)
        Color(1, 1, 1, 0.94 * alpha)
        Triangle(points=[bx + 108, by + 2,
                         bx + 132, by + 2,
                         bx + 136, by - 16])

    # ---------- Персонажи ----------
    def _draw_character(self, cx, cy, base, anim, target_h=160):
        sprite = self._sprite_variant(base, anim)
        scx, scy = anim.get_scale()
        y_off = anim.get_y_offset()

        if sprite in self.textures:
            Color(1, 1, 1, 1)
            tex = self.textures[sprite]
            aspect = self.tex_aspect[sprite]
            h = target_h * scy
            w = h * aspect * scx
            draw_x = cx - w / 2
            draw_y = cy + y_off
            Rectangle(texture=tex, pos=(draw_x, draw_y), size=(w, h))
        else:
            w = 85 * scx
            h = target_h * scy
            draw_x = cx - w / 2
            draw_y = cy + y_off
            is_olivia = (base == 'olivia')
            Color(0.92, 0.2, 0.18) if is_olivia else Color(1.0, 0.82, 0.15)
            RoundedRectangle(pos=(draw_x + w * 0.15, draw_y + h * 0.12),
                             size=(w * 0.7, h * 0.46), radius=[12])
            Color(0.98, 0.85, 0.72)
            Ellipse(pos=(draw_x + w * 0.24, draw_y + h * 0.58),
                    size=(w * 0.52, h * 0.32))

    # ---------- Котики с большими ушками ----------
    def _draw_cat(self, cat):
        cx, cy = cat['x'], cat['y']
        base_size = cat['size']

        if cat['is_gold']:
            t = Clock.get_boottime()
            glow = 0.25 + 0.1 * math.sin(t * 8)
            Color(1, 0.88, 0.3, glow)
            Ellipse(pos=(cx - base_size * 0.70, cy - base_size * 0.68),
                    size=(base_size * 1.40, base_size * 1.40))

        if cat['type'] in self.textures:
            Color(1, 1, 1, 1)
            tex = self.textures[cat['type']]
            aspect = self.tex_aspect[cat['type']]
            h = base_size
            w = h * aspect
            Rectangle(texture=tex, pos=(cx - w / 2, cy - h / 2), size=(w, h))
            if cat['is_gold']:
                self._draw_crown(cx, cy + base_size * 0.42, base_size * 0.32)
            return

        s = base_size / 72.0

        if cat['is_gold']:
            fur, fur_dark, belly = (1.0, 0.82, 0.18), (0.88, 0.62, 0.08), (1.0, 0.94, 0.65)
        elif cat['type'] == 'cat_orange':
            fur, fur_dark, belly = (0.98, 0.58, 0.20), (0.82, 0.40, 0.10), (1.0, 0.88, 0.72)
        elif cat['type'] == 'cat_gray':
            fur, fur_dark, belly = (0.66, 0.68, 0.74), (0.48, 0.50, 0.56), (0.88, 0.89, 0.93)
        elif cat['type'] == 'cat_black':
            fur, fur_dark, belly = (0.20, 0.20, 0.26), (0.12, 0.12, 0.16), (0.34, 0.34, 0.42)
        else:
            fur, fur_dark, belly = (0.98, 0.97, 0.95), (0.84, 0.82, 0.78), (1, 1, 1)

        # Хвост
        Color(*fur_dark)
        Line(points=[cx + 20 * s, cy - 12 * s,
                     cx + 32 * s, cy - 24 * s,
                     cx + 24 * s, cy - 32 * s],
             width=6 * s, cap='round')

        # Тело
        Color(*fur)
        Ellipse(pos=(cx - 20 * s, cy - 24 * s), size=(40 * s, 36 * s))
        Color(*belly)
        Ellipse(pos=(cx - 11 * s, cy - 20 * s), size=(22 * s, 22 * s))

        # Лапки
        Color(*belly)
        Ellipse(pos=(cx - 22 * s, cy - 22 * s), size=(13 * s, 11 * s))
        Ellipse(pos=(cx + 9 * s, cy - 22 * s), size=(13 * s, 11 * s))
        Ellipse(pos=(cx - 25 * s, cy + 0 * s), size=(12 * s, 15 * s))
        Ellipse(pos=(cx + 13 * s, cy + 0 * s), size=(12 * s, 15 * s))

        # --- БОЛЬШИЕ УШКИ (торчат высоко над головой) ---
        # Левое ушко
        Color(*fur)
        Triangle(points=[cx - 22 * s, cy + 26 * s,
                         cx - 19 * s, cy + 56 * s,
                         cx - 2 * s, cy + 34 * s])
        # Правое ушко
        Triangle(points=[cx + 22 * s, cy + 26 * s,
                         cx + 19 * s, cy + 56 * s,
                         cx + 2 * s, cy + 34 * s])
        # Розовые внутренности ушек
        Color(1.0, 0.66, 0.74)
        Triangle(points=[cx - 17 * s, cy + 31 * s,
                         cx - 16 * s, cy + 49 * s,
                         cx - 7 * s, cy + 36 * s])
        Triangle(points=[cx + 17 * s, cy + 31 * s,
                         cx + 16 * s, cy + 49 * s,
                         cx + 7 * s, cy + 36 * s])

        # Голова
        Color(*fur)
        Ellipse(pos=(cx - 22 * s, cy + 2 * s), size=(44 * s, 38 * s))

        # Полосочки на лбу
        if cat['type'] not in ('cat_white', 'cat_black') or cat['is_gold']:
            Color(*fur_dark)
            for dx in (-6, 0, 6):
                Line(points=[cx + (dx - 1.5) * s, cy + 34 * s,
                             cx + dx * s, cy + 28 * s], width=2.5 * s)

        # Мордочка
        Color(*belly)
        Ellipse(pos=(cx - 13 * s, cy + 4 * s), size=(26 * s, 18 * s))

        # Глазки
        eye_y = cy + 15 * s
        for ex_off in (-9.5, 9.5):
            ex = cx + ex_off * s
            Color(1, 1, 1)
            Ellipse(pos=(ex - 6 * s, eye_y - 6.5 * s), size=(12 * s, 13 * s))
            Color(0.12, 0.12, 0.18)
            Ellipse(pos=(ex - 4 * s, eye_y - 5 * s), size=(8.5 * s, 10 * s))
            Color(1, 1, 1)
            Ellipse(pos=(ex - 2 * s, eye_y + 1 * s), size=(3.5 * s, 3.5 * s))

        # Носик и ротик
        Color(1, 0.45, 0.55)
        Triangle(points=[cx - 3 * s, cy + 11 * s,
                         cx + 3 * s, cy + 11 * s,
                         cx, cy + 7.5 * s])

        Color(0.35, 0.2, 0.2)
        Line(points=[cx, cy + 7.5 * s, cx - 4 * s, cy + 4.5 * s,
                     cx - 7 * s, cy + 6.5 * s], width=1.8 * s)
        Line(points=[cx, cy + 7.5 * s, cx + 4 * s, cy + 4.5 * s,
                     cx + 7 * s, cy + 6.5 * s], width=1.8 * s)

        # Усики
        Color(0.3, 0.25, 0.25, 0.7)
        Line(points=[cx - 13 * s, cy + 9 * s, cx - 27 * s, cy + 11 * s], width=1.4 * s)
        Line(points=[cx - 13 * s, cy + 6 * s, cx - 27 * s, cy + 5 * s], width=1.4 * s)
        Line(points=[cx + 13 * s, cy + 9 * s, cx + 27 * s, cy + 11 * s], width=1.4 * s)
        Line(points=[cx + 13 * s, cy + 6 * s, cx + 27 * s, cy + 5 * s], width=1.4 * s)

        # Румянец
        Color(1, 0.5, 0.55, 0.45)
        Ellipse(pos=(cx - 17 * s, cy + 6 * s), size=(7 * s, 4 * s))
        Ellipse(pos=(cx + 10 * s, cy + 6 * s), size=(7 * s, 4 * s))

        # Коронка золотому котику (между ушками)
        if cat['is_gold']:
            self._draw_crown(cx, cy + 42 * s, 20 * s)

    def _draw_crown(self, cx, cy, w):
        h = w * 0.72
        Color(1, 0.86, 0.15)
        Line(points=[cx - w * 0.5, cy,
                     cx - w * 0.55, cy + h,
                     cx - w * 0.18, cy + h * 0.45,
                     cx, cy + h * 1.05,
                     cx + w * 0.18, cy + h * 0.45,
                     cx + w * 0.55, cy + h,
                     cx + w * 0.5, cy,
                     cx - w * 0.5, cy], width=3, close=True)
        Color(1, 0.4, 0.5)
        Ellipse(pos=(cx - 3, cy + h * 0.2), size=(6, 6))

    def _draw_particles(self):
        for p in self.particles:
            alpha = max(0, p.life / p.max_life)
            Color(p.color[0], p.color[1], p.color[2], alpha)
            r = 8 * (0.45 + alpha * 0.55)
            Ellipse(pos=(p.x - r, p.y), size=(r, r))
            Ellipse(pos=(p.x, p.y), size=(r, r))
            Triangle(points=[p.x - r * 1.05, p.y + r * 0.25,
                             p.x + r * 1.05, p.y + r * 0.25,
                             p.x, p.y - r * 1.35])

    def _draw_hearts(self):
        base_x = VW - 46
        base_y = VH - 46
        for i in range(3):
            x = base_x - i * 28
            y = base_y
            if i < self.lives:
                Color(1, 0.25, 0.35, 1)
            else:
                Color(0.35, 0.30, 0.40, 0.55)
            r = 8
            Ellipse(pos=(x - r, y), size=(r, r))
            Ellipse(pos=(x, y), size=(r, r))
            Triangle(points=[x - r * 1.05, y + r * 0.25,
                             x + r * 1.05, y + r * 0.25,
                             x, y - r * 1.35])

    def _draw_level_banner(self):
        if self.level_banner_t <= 0:
            return
        alpha = min(1.0, self.level_banner_t * 2.2)
        Color(0.15, 0.10, 0.25, 0.62 * alpha)
        RoundedRectangle(pos=(VW * 0.08, 500),
                         size=(VW * 0.84, 78), radius=[22])
        Color(1, 0.88, 0.25, alpha)
        Line(rounded_rectangle=(VW * 0.08, 500, VW * 0.84, 78, 22), width=3)

    def _touch_to_virtual_x(self, x):
        if self.width <= 0:
            return VW / 2
        return x / self.width * VW

    def on_touch_down(self, touch):
        if self.state != 'playing':
            return super().on_touch_down(touch)
        vx = self._touch_to_virtual_x(touch.x)
        self.olivia_x = max(65, min(VW - 55, vx))
        return True

    def on_touch_move(self, touch):
        if self.state != 'playing':
            return super().on_touch_move(touch)
        vx = self._touch_to_virtual_x(touch.x)
        self.olivia_x = max(65, min(VW - 55, vx))
        return True


class OliviaApp(App):
    title = "Оливия и сестрёнка спасают котиков"

    def build(self):
        self.game = Game()
        return self.game

    def on_pause(self):
        if hasattr(self, 'game'):
            self.game.pause_music()
        return True

    def on_resume(self):
        if hasattr(self, 'game'):
            self.game.resume_music()


if __name__ == "__main__":
    OliviaApp().run()
