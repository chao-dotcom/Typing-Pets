"""Automated unit and GUI smoke tests for Typing Pets."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from input_tracker import GlobalInputTracker
from keyboard_layout import KEY_SLOTS, vk_to_key_id
from main import TypingPetsApp
from pet_engine import (
    ORANGE_DECAY_SECONDS,
    ORANGE_IDLE_HOLD,
    PET_ORDER,
    PetEngine,
)
from sprites import SpriteAtlas


class TestTypingPets(unittest.TestCase):
    def test_per_key_mapping_and_tracker_lifecycle(self) -> None:
        self.assertEqual(vk_to_key_id(ord("L")), "L")
        self.assertEqual(vk_to_key_id(0x20), "SPACE")
        self.assertEqual(vk_to_key_id(0x0D), "ENTER")

        tracker = GlobalInputTracker()
        self.assertTrue(tracker.start())
        self.assertTrue(tracker.hook_active)
        tracker.paused = True
        self.assertTrue(tracker.paused)
        tracker.paused = False
        delta = tracker.drain()
        self.assertEqual(delta.total_keys, 0)
        self.assertEqual(delta.key_counts, {})
        tracker.stop()
        self.assertFalse(tracker.hook_active)

    def test_bounce_and_orange_heat_warmup_and_decay_keeps_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            engine = PetEngine(Path(tmp) / "save.json")

            # Pressing 'L' triggers bounce and warms orange_heat progressively faster
            engine.apply_input({"L": 2}, total_keys=2, now_ts=100.0)
            key_l = engine.keys["L"]
            self.assertGreater(key_l.bounce_timer, 0.0)
            first_gain = key_l.orange_heat
            self.assertGreater(first_gain, 0.0)
            self.assertLess(first_gain, 1.0)
            self.assertEqual(engine.today_key_totals["L"], 2)

            # Next 2 presses gain strictly MORE heat than the first 2 (progressive acceleration)
            engine.apply_input({"L": 2}, total_keys=2, now_ts=101.0)
            second_gain = key_l.orange_heat - first_gain
            self.assertGreater(second_gain, first_gain)

            # Typing more on 'L' brings orange_heat up to 1.0
            engine.apply_input({"L": 6}, total_keys=6, now_ts=105.0)
            self.assertEqual(key_l.orange_heat, 1.0)
            self.assertEqual(engine.today_key_totals["L"], 10)

            # 3 selectable stages: fast warms faster than medium, medium faster than slow
            for mode, attr_key in (("slow", "A"), ("medium", "S"), ("fast", "D")):
                engine.orange_speed = mode
                engine.apply_input({attr_key: 2}, total_keys=2, now_ts=106.0)
            self.assertLess(engine.keys["A"].orange_heat, engine.keys["S"].orange_heat)
            self.assertLess(engine.keys["S"].orange_heat, engine.keys["D"].orange_heat)

            # When idle past ORANGE_IDLE_HOLD, orange_heat fades back to 0.0 while counts stay intact
            idle_now = 105.0 + ORANGE_IDLE_HOLD + 2.0
            engine.tick(ORANGE_DECAY_SECONDS * 0.5, now_ts=idle_now)
            self.assertLess(key_l.orange_heat, 1.0)
            self.assertGreater(key_l.orange_heat, 0.0)
            self.assertEqual(engine.today_key_totals["L"], 10)

            engine.tick(ORANGE_DECAY_SECONDS, now_ts=idle_now + ORANGE_DECAY_SECONDS)
            self.assertEqual(key_l.orange_heat, 0.0)
            self.assertEqual(engine.today_key_totals["L"], 10)

    def test_all_pets_unlocked_focus_likability_and_top_3(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            save_path = Path(tmp) / "save.json"
            engine = PetEngine(save_path)

            ok, _ = engine.toggle_pet_active("corgi")
            self.assertTrue(ok)
            self.assertIn("corgi", engine.active_pets)

            engine.select_focus_pet("corgi")
            engine.apply_input({"A": 200}, total_keys=200, now_ts=10.0)
            self.assertGreater(engine.pet_likability["corgi"], 5.0)

            engine.select_focus_pet("chicken")
            engine.apply_input({"A": 50}, total_keys=50, now_ts=11.0)
            top3 = engine.top_liked_pets(3)
            self.assertEqual(len(top3), 3)
            self.assertEqual(top3[0][0].id, "corgi")
            self.assertEqual(top3[1][0].id, "chicken")

            engine.save()
            reloaded = PetEngine(save_path)
            self.assertEqual(reloaded.focus_pet_id, "chicken")
            self.assertIn("corgi", reloaded.active_pets)

    def test_daily_random_key_changes_across_days(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            save_path = Path(tmp) / "save.json"
            engine = PetEngine(save_path)
            first_key = engine.daily_key_id
            self.assertIn(first_key, engine.keys)

            engine.stats.today_date = "2000-01-01"
            engine._roll_day_if_needed()
            self.assertIn(engine.daily_key_id, engine.keys)
            self.assertNotEqual(engine.daily_key_id, first_key)

    def test_sprite_atlas_completeness_without_crops(self) -> None:
        atlas = SpriteAtlas()
        self.assertFalse(hasattr(atlas, "crops"))
        self.assertIn("sparkle", atlas.props)
        self.assertIn("heart", atlas.props)
        self.assertEqual(len(PET_ORDER), 10)
        self.assertNotIn("dalmatian", PET_ORDER)
        self.assertNotIn("retriever", PET_ORDER)
        for pid in PET_ORDER:
            for state in ("idle", "walk", "sleep"):
                for facing in (-1, 1):
                    if pid == "chicken":
                        self.assertIn((state, facing), atlas.chicken)
                    elif pid in ("bichon", "corgi", "shiba", "dachshund"):
                        self.assertIn((pid, state, facing), atlas.dogs)
                    else:
                        self.assertIn((pid, state, facing), atlas.bonus_animals)

    def test_gui_smoke_render_drawers_and_left_alignment(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            import main as app_mod

            orig_save = app_mod.SAVE_PATH
            app_mod.SAVE_PATH = Path(tmp) / "test_save.json"
            try:
                app = TypingPetsApp()
                try:
                    app.engine.apply_input(
                        {"L": 10, "E": 25},
                        total_keys=35,
                        key_centers=app.key_centers,
                    )
                    app.engine.tick(0.1)
                    img = app._render_scene()
                    self.assertGreater(img.width, 300)
                    self.assertGreater(img.height, 130)
                    self.assertEqual(len(app.key_rects), len(KEY_SLOTS))

                    # Verify taskbar APPWINDOW flag is active and tray helper initialized cleanly
                    import ctypes
                    hwnd = ctypes.windll.user32.GetAncestor(app.root.winfo_id(), 2)
                    exstyle = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
                    self.assertTrue(bool(exstyle & 0x00040000))
                    self.assertFalse(bool(exstyle & 0x00000080))
                    self.assertIsNotNone(app.tray)

                    for tab in ("stats", "pets", "settings"):
                        app._toggle_drawer(tab)
                        app.root.update()
                        self.assertIsNotNone(app.drawer_window)

                    # Switching widget size keeps Settings drawer left-aligned with keyboard
                    app.root.geometry("+120+400")
                    app.root.update()
                    for scale_val in (0.85, 1.18, 1.0):
                        app._set_widget_scale(scale_val)
                        app.root.update()
                        self.assertEqual(app.drawer_window.winfo_x(), app.root.winfo_x())

                    for subtab in ("summary", "keys"):
                        app._stats_subtab = subtab
                        app._open_drawer("stats")
                        app.root.update()

                    app._toggle_minimize()
                    app.root.update()
                    app._toggle_minimize()
                    app.root.update()
                finally:
                    app.quit_app()
            finally:
                app_mod.SAVE_PATH = orig_save


if __name__ == "__main__":
    unittest.main()
