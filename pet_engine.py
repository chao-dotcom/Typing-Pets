"""Minimalist keyboard typing & pet companion engine.

Tracks per-key bounce animation, 3-minute active orange warmup (with gentle
fade back to plain white/gray when idle), unlocked pet roster, focus-pet
likability, and typing totals — with all farming/crops and mouse tracking removed.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
import json
import math
from pathlib import Path
import random
import time
from typing import Any

from keyboard_layout import KEY_SLOTS


ORANGE_SPEED_BASE: dict[str, float] = {
    "slow": 0.040,
    "medium": 0.160,
    "fast": 0.320,
}
ORANGE_ACCEL_FACTOR = 2.2       # Warms progressively faster as heat builds
ORANGE_IDLE_HOLD = 4.0          # Seconds before idle key begins cooling back to white
ORANGE_DECAY_SECONDS = 45.0     # Smoothly fades orange back to plain white/gray over 45s


@dataclass(frozen=True)
class PetDef:
    id: str
    name: str
    species: str
    kind: str  # "chicken" | "dog" | "bonus"
    speed: float
    description: str


PET_CATALOG: dict[str, PetDef] = {
    "chicken": PetDef("chicken", "Pip", "Little Chicken", "chicken", 24.0, "Cheerful little chick hopping around your keys."),
    "bichon": PetDef("bichon", "Snowball", "Fluffy Bichon", "dog", 22.0, "Fluffy white pup who loves steady typing."),
    "corgi": PetDef("corgi", "Toast", "Pembroke Corgi", "dog", 26.0, "Short-legged loaf with happy tail wags."),
    "shiba": PetDef("shiba", "Miso", "Shiba Inu", "dog", 29.0, "Alert curled-tail pup with cozy energy."),
    "dachshund": PetDef("dachshund", "Pretzel", "Dachshund", "dog", 24.0, "Long sausage pup who trots by the keys."),
    "bunny": PetDef("bunny", "Mochi", "Bunny", "bonus", 27.0, "Soft-eared bunny hopping above your keyboard."),
    "duck": PetDef("duck", "Puddle", "Duck", "bonus", 20.0, "Waddles happily around the desk pad."),
    "sheep": PetDef("sheep", "Baa", "Sheep", "bonus", 15.0, "Fluffy calm cloud wandering quietly."),
    "cat": PetDef("cat", "Yuzu", "Calico Cat", "bonus", 24.0, "Purrs quietly beside your keyboard."),
    "fox": PetDef("fox", "Amber", "Fox", "bonus", 30.0, "Gentle companion with a fluffy tail."),
}
PET_ORDER: tuple[str, ...] = tuple(PET_CATALOG.keys())
KEY_IDS: tuple[str, ...] = tuple(slot.key_id for slot in KEY_SLOTS)


@dataclass
class KeyState:
    """Visual animation and orange warmth state of a single keycap."""

    bounce_timer: float = 0.0
    last_press_ts: float | None = None
    orange_heat: float = 0.0  # 0.0 = plain white/gray, 1.0 = warm orange


@dataclass
class AnimalEntity:
    pet_id: str
    kind: str
    name: str
    x: float
    y: float
    target_x: float
    target_y: float
    facing: int = 1
    state: str = "idle"
    state_timer: float = 2.0
    anim_phase: float = 0.0
    heart_timer: float = 0.0


@dataclass
class Particle:
    kind: str  # sparkle | heart
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float


@dataclass
class TypingStats:
    today_date: str = ""
    total_keys: int = 0
    today_keys: int = 0


class PetEngine:
    """Per-key bounce & 3-minute orange warmth engine with unlocked pet likability."""

    def __init__(self, save_path: Path) -> None:
        self.save_path = save_path

        self.keys: dict[str, KeyState] = {slot.key_id: KeyState() for slot in KEY_SLOTS}
        self.key_totals: dict[str, int] = {}
        self.today_key_totals: dict[str, int] = {}

        self.stats = TypingStats(today_date=date.today().isoformat())
        self.daily_key_id: str = random.choice(KEY_IDS)

        # All pets unlocked from the start; user picks which are called out & which 1 pet to please today
        self.active_pets: list[str] = ["chicken", "bichon"]
        self.focus_pet_id: str = "bichon"
        self.pet_likability: dict[str, float] = {pid: 0.0 for pid in PET_ORDER}

        # Settings
        self.always_on_top: bool = True
        self.sound_enabled: bool = False
        self.orange_speed: str = "medium"
        self.ui_scale_pref: float = 1.0
        self.opacity: float = 0.96
        self.window_pos: tuple[int, int] | None = None

        # Runtime state
        self.entities: list[AnimalEntity] = []
        self.particles: list[Particle] = []
        self.pending_sounds: list[str] = []
        self.toast_text: str = ""
        self.toast_timer: float = 0.0
        self._typing_pulse: float = 0.0

        self.load()
        self._sync_entities()

    @property
    def typing_pulse(self) -> float:
        return self._typing_pulse

    def top_liked_pets(self, limit: int = 3) -> list[tuple[PetDef, float]]:
        ranked = sorted(
            ((PET_CATALOG[pid], self.pet_likability.get(pid, 0.0)) for pid in PET_ORDER),
            key=lambda item: (-item[1], PET_ORDER.index(item[0].id)),
        )
        return ranked[:limit]

    def _pick_random_daily_key(self, exclude: str | None = None) -> str:
        if len(KEY_IDS) <= 1:
            return KEY_IDS[0]
        pool = [kid for kid in KEY_IDS if kid != exclude]
        return random.choice(pool)

    def _roll_day_if_needed(self) -> None:
        today = date.today().isoformat()
        if self.stats.today_date != today:
            self.stats.today_date = today
            self.stats.today_keys = 0
            self.today_key_totals = {}
            self.daily_key_id = self._pick_random_daily_key(exclude=self.daily_key_id)
        elif self.daily_key_id not in self.keys:
            self.daily_key_id = self._pick_random_daily_key()

    def _sync_entities(self) -> None:
        existing = {e.pet_id: e for e in self.entities}
        synced: list[AnimalEntity] = []
        for idx, pid in enumerate(self.active_pets):
            pdef = PET_CATALOG.get(pid)
            if pdef is None:
                continue
            ent = existing.get(pid)
            if ent is None:
                x = 64.0 + (idx * 50.0) % 290.0
                y = 68.0 + (idx % 3) * 27.0
                ent = AnimalEntity(
                    pet_id=pid,
                    kind=pdef.kind,
                    name=pdef.name,
                    x=x,
                    y=y,
                    target_x=x,
                    target_y=y,
                    facing=1 if idx % 2 == 0 else -1,
                )
            synced.append(ent)
        self.entities = synced

    def push_toast(self, text: str, duration: float = 2.4) -> None:
        self.toast_text = text
        self.toast_timer = duration

    def select_focus_pet(self, pet_id: str) -> str:
        if pet_id not in PET_CATALOG:
            return "Unknown pet."
        self.focus_pet_id = pet_id
        if pet_id not in self.active_pets:
            self.active_pets.append(pet_id)
            self._sync_entities()
        pdef = PET_CATALOG[pet_id]
        return f"Now pleasing {pdef.name} ({pdef.species})!"

    def cycle_focus_pet(self) -> str:
        pool = self.active_pets if self.active_pets else list(PET_ORDER)
        if self.focus_pet_id in pool:
            idx = (pool.index(self.focus_pet_id) + 1) % len(pool)
        else:
            idx = 0
        return self.select_focus_pet(pool[idx])

    def toggle_pet_active(self, pet_id: str) -> tuple[bool, str]:
        if pet_id not in PET_CATALOG:
            return False, "Unknown pet."
        pdef = PET_CATALOG[pet_id]
        if pet_id in self.active_pets:
            if len(self.active_pets) <= 1:
                return False, "Keep at least one pet out!"
            self.active_pets.remove(pet_id)
            if self.focus_pet_id == pet_id:
                self.focus_pet_id = self.active_pets[0]
            self._sync_entities()
            return True, f"{pdef.name} went to rest."
        self.active_pets.append(pet_id)
        self._sync_entities()
        return True, f"{pdef.name} ({pdef.species}) came out to play!"

    def _reward_focus_pet(self, amount: float) -> None:
        if amount <= 0.0:
            return
        prev = int(self.pet_likability.get(self.focus_pet_id, 0.0))
        new_val = self.pet_likability.get(self.focus_pet_id, 0.0) + amount
        self.pet_likability[self.focus_pet_id] = round(new_val, 3)
        if int(new_val) > prev:
            for ent in self.entities:
                if ent.pet_id == self.focus_pet_id:
                    self._spawn_particle("heart", ent.x, ent.y - 24, 0.0, -18.0, 0.85)
                    self.pending_sounds.append("pet")
                    break

    def apply_input(
        self,
        key_counts: dict[str, int],
        total_keys: int,
        key_centers: dict[str, tuple[float, float]] | None = None,
        now_ts: float | None = None,
    ) -> None:
        """Apply per-key typing (with bounce & 3-min orange warmup) and pet bond."""
        self._roll_day_if_needed()
        now = time.monotonic() if now_ts is None else now_ts

        # Typing -> Key bounce + 3-min orange warmup + gentle pet bond
        if total_keys > 0:
            self.stats.total_keys += total_keys
            self.stats.today_keys += total_keys
            self._typing_pulse = min(1.0, self._typing_pulse + total_keys * 0.22)
            self._reward_focus_pet(total_keys * 0.04)

            for key_id, count in key_counts.items():
                self.key_totals[key_id] = self.key_totals.get(key_id, 0) + count
                self.today_key_totals[key_id] = self.today_key_totals.get(key_id, 0) + count

                key_state = self.keys.get(key_id)
                if key_state is None:
                    continue

                # Trigger soft squash-and-stretch bounce visual
                key_state.bounce_timer = 0.38

                # Progressively accelerating warmth into orange based on selected stage
                key_state.last_press_ts = now
                base_step = ORANGE_SPEED_BASE.get(self.orange_speed, 0.160)
                for _ in range(count):
                    step = base_step * (1.0 + ORANGE_ACCEL_FACTOR * key_state.orange_heat)
                    key_state.orange_heat = min(1.0, key_state.orange_heat + step)
                    if key_state.orange_heat >= 1.0:
                        break

                if key_centers and key_id in key_centers:
                    px, py = key_centers[key_id]
                    self._spawn_particle(
                        "sparkle",
                        px + random.uniform(-6, 6),
                        py - random.uniform(6, 14),
                        random.uniform(-6, 6),
                        random.uniform(-18, -8),
                        0.45,
                    )

    def tick(self, dt: float, now_ts: float | None = None) -> None:
        self._roll_day_if_needed()
        now = time.monotonic() if now_ts is None else now_ts

        self._typing_pulse = max(0.0, self._typing_pulse - dt * 0.9)

        if self.toast_timer > 0.0:
            self.toast_timer = max(0.0, self.toast_timer - dt)

        for key_state in self.keys.values():
            if key_state.bounce_timer > 0.0:
                key_state.bounce_timer = max(0.0, key_state.bounce_timer - dt)
            # Orange gradually fades back to plain white/gray after stopping presses on that key
            if key_state.orange_heat > 0.0:
                if key_state.last_press_ts is None or (now - key_state.last_press_ts) > ORANGE_IDLE_HOLD:
                    key_state.orange_heat = max(0.0, key_state.orange_heat - dt / ORANGE_DECAY_SECONDS)

        self._update_animals(dt)
        self._update_particles(dt)

    def _update_animals(self, dt: float) -> None:
        for ent in self.entities:
            pdef = PET_CATALOG.get(ent.pet_id)
            speed = pdef.speed if pdef else 24.0
            ent.anim_phase += dt * (5.0 if ent.state == "walk" else 2.5)
            if ent.heart_timer > 0.0:
                ent.heart_timer = max(0.0, ent.heart_timer - dt)

            if ent.state == "walk":
                dx = ent.target_x - ent.x
                dy = ent.target_y - ent.y
                dist = math.hypot(dx, dy)
                if dist < 2.5:
                    ent.state = "sleep" if random.random() < 0.22 else "idle"
                    ent.state_timer = random.uniform(1.6, 4.0)
                else:
                    if abs(dx) > 0.8:
                        ent.facing = 1 if dx > 0 else -1
                    step = min(dist, speed * dt)
                    ent.x += (dx / dist) * step
                    ent.y += (dy / dist) * step
            else:
                ent.state_timer -= dt
                if ent.state_timer <= 0.0:
                    if random.random() < 0.74:
                        ent.target_x = random.uniform(28, 394)
                        ent.target_y = random.choice([42.0, 68.0, 95.0, 122.0, 148.0]) + random.uniform(-2, 2)
                        ent.state = "walk"
                    else:
                        ent.state = "sleep" if random.random() < 0.30 else "idle"
                        ent.state_timer = random.uniform(1.8, 4.2)

    def _update_particles(self, dt: float) -> None:
        alive: list[Particle] = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0.0:
                continue
            p.x += p.vx * dt
            p.y += p.vy * dt
            alive.append(p)
        self.particles = alive

    def _spawn_particle(
        self,
        kind: str,
        x: float,
        y: float,
        vx: float,
        vy: float,
        life: float,
    ) -> None:
        if len(self.particles) >= 48:
            return
        self.particles.append(Particle(kind=kind, x=x, y=y, vx=vx, vy=vy, life=life, max_life=life))

    def save(self) -> None:
        self._roll_day_if_needed()
        data: dict[str, Any] = {
            "stats": asdict(self.stats),
            "daily_key_id": self.daily_key_id,
            "key_totals": self.key_totals,
            "today_key_totals": self.today_key_totals,
            "active_pets": self.active_pets,
            "focus_pet_id": self.focus_pet_id,
            "pet_likability": {k: round(v, 2) for k, v in self.pet_likability.items()},
            "settings": {
                "always_on_top": self.always_on_top,
                "sound_enabled": self.sound_enabled,
                "orange_speed": self.orange_speed,
                "ui_scale_pref": self.ui_scale_pref,
                "opacity": self.opacity,
                "window_pos": list(self.window_pos) if self.window_pos else None,
            },
        }
        try:
            tmp = self.save_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            tmp.replace(self.save_path)
        except OSError:
            pass

    def load(self) -> None:
        if not self.save_path.exists():
            return
        try:
            data = json.loads(self.save_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return

        raw_stats = data.get("stats", {})
        if isinstance(raw_stats, dict):
            for k in ("total_keys", "today_keys"):
                setattr(self.stats, k, int(raw_stats.get(k, 0)))
            self.stats.today_date = str(raw_stats.get("today_date", date.today().isoformat()))

        saved_daily_key = data.get("daily_key_id")
        if isinstance(saved_daily_key, str) and saved_daily_key in self.keys:
            self.daily_key_id = saved_daily_key
        else:
            self.daily_key_id = self._pick_random_daily_key()

        for dict_name in ("key_totals", "today_key_totals"):
            raw = data.get(dict_name, {})
            if isinstance(raw, dict):
                setattr(self, dict_name, {str(k): int(v) for k, v in raw.items()})

        raw_active = data.get("active_pets", ["chicken", "bichon"])
        if isinstance(raw_active, list):
            self.active_pets = [p for p in raw_active if p in PET_CATALOG] or ["chicken", "bichon"]

        fp = str(data.get("focus_pet_id", "bichon"))
        self.focus_pet_id = fp if fp in PET_CATALOG else self.active_pets[0]

        raw_like = data.get("pet_likability", {})
        if isinstance(raw_like, dict):
            for pid in PET_ORDER:
                self.pet_likability[pid] = max(0.0, float(raw_like.get(pid, 0.0)))

        raw_settings = data.get("settings", {})
        if isinstance(raw_settings, dict):
            self.always_on_top = bool(raw_settings.get("always_on_top", True))
            self.sound_enabled = bool(raw_settings.get("sound_enabled", False))
            ospeed = str(raw_settings.get("orange_speed", "medium"))
            self.orange_speed = ospeed if ospeed in ORANGE_SPEED_BASE else "medium"
            self.ui_scale_pref = max(0.8, min(1.3, float(raw_settings.get("ui_scale_pref", 1.0))))
            self.opacity = max(0.60, min(1.0, float(raw_settings.get("opacity", 0.96))))
            wp = raw_settings.get("window_pos")
            if isinstance(wp, list) and len(wp) == 2:
                self.window_pos = (int(wp[0]), int(wp[1]))

        self._roll_day_if_needed()
