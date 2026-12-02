"""Typing Pets — Plain white-black-gray desktop typing & pet widget for Windows."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import math
import os
from pathlib import Path
import sys
import time
import tkinter as tk
import tkinter.font as tkfont
from PIL import Image, ImageDraw, ImageFont, ImageTk

from input_tracker import GlobalInputTracker
from keyboard_layout import KEY_SLOTS
from pet_engine import PET_CATALOG, PET_ORDER, PetEngine
from sound_fx import CozySoundFX
from sprites import SpriteAtlas
from tray_icon import WindowsTrayIcon


if getattr(sys, "frozen", False):
    RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    APP_DIR = Path(sys.executable).resolve().parent
else:
    RESOURCE_DIR = Path(__file__).resolve().parent
    APP_DIR = RESOURCE_DIR


def _resolve_save_path() -> Path:
    candidate = APP_DIR / "pet_save.json"
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        probe = APP_DIR / ".write_probe.tmp"
        probe.write_text("", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return candidate
    except OSError:
        fallback_dir = Path.home() / ".typing_pets"
        fallback_dir.mkdir(parents=True, exist_ok=True)
        return fallback_dir / "pet_save.json"


SAVE_PATH = _resolve_save_path()
ICON_PATH = RESOURCE_DIR / "assets" / "typing_pets.ico"

SCENE_W = 422
SCENE_H = 160
KEY_ORIGIN_X = 16
KEY_ORIGIN_Y = 13
KEY_UNIT_W = 26.0
KEY_ROW_H = 27.0

TICK_MS = 25
SAVE_INTERVAL_SEC = 15.0
TRANSPARENT_KEY = "#010203"

# White - Black - Gray Palette (+ Orange for active keys & Called-Out pet borders)
BG_BAR = "#18181b"
BG_BAR_BORDER = "#18181b"
BG_BAR_BTN = "#27272a"
BG_BAR_BTN_ACTIVE = "#3f3f46"
BAR_BTN_FG = "#ffffff"

BG_WHITE = "#ffffff"
BG_CARD = "#f4f4f5"
BG_CARD_ALT = "#e4e4e7"
BORDER_DARK = "#18181b"
BORDER_GRAY = "#a1a1aa"
TEXT_BLACK = "#111111"
TEXT_MUTED = "#52525b"
TEXT_LIGHT = "#fafafa"
ACCENT_BLACK = "#18181b"
ACCENT_GRAY = "#71717a"
ACCENT_ORANGE = "#ff9642"
ACCENT_ORANGE_DARK = "#c2590a"
BG_ORANGE_SOFT = "#fff7ed"


def _enable_dpi_awareness() -> float:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    try:
        dpi = ctypes.windll.user32.GetDpiForSystem()
        return max(1.0, min(2.0, dpi / 96.0))
    except Exception:
        return 1.0


def _get_work_area() -> tuple[int, int, int, int]:
    rect = wintypes.RECT()
    ok = ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(rect), 0)
    if ok:
        return int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)
    return 0, 0, 1280, 720


def _lerp_hex(c1: str, c2: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    return f"#{int(r1 + (r2 - r1) * t):02x}{int(g1 + (g2 - g1) * t):02x}{int(b1 + (b2 - b1) * t):02x}"


def _format_compact_count(val: int) -> str:
    if val >= 100000:
        return f"{val // 1000}k"
    if val >= 1000:
        return f"{val / 1000:.1f}k"
    return str(val)


def _find_pil_font_path(prefer_mono: bool = False) -> str | None:
    if prefer_mono:
        candidates = [
            r"C:\Windows\Fonts\DejaVuSansMono-Bold.ttf",
            r"C:\Windows\Fonts\consolab.ttf",
            r"C:\Windows\Fonts\CascadiaMono.ttf",
        ]
    else:
        candidates = [
            r"C:\Windows\Fonts\Rubik-Bold.ttf",
            r"C:\Windows\Fonts\DejaVuSans-Bold.ttf",
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\consolab.ttf",
        ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def _enable_taskbar_icon(root: tk.Tk, icon_path: Path | None = None) -> None:
    """Ensure a borderless (overrideredirect) Tk window shows in the Windows taskbar with its icon."""
    try:
        root.update_idletasks()
        root.update()
        user32 = ctypes.windll.user32
        GA_ROOT = 2
        hwnd = user32.GetAncestor(root.winfo_id(), GA_ROOT) or user32.GetParent(root.winfo_id()) or root.winfo_id()

        if icon_path and icon_path.exists():
            IMAGE_ICON = 1
            LR_LOADFROMFILE = 0x00000010
            WM_SETICON = 0x0080
            hicon_sm = user32.LoadImageW(None, str(icon_path), IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
            hicon_lg = user32.LoadImageW(None, str(icon_path), IMAGE_ICON, 32, 32, LR_LOADFROMFILE)
            if hicon_sm:
                user32.SendMessageW(hwnd, WM_SETICON, 0, hicon_sm)
            if hicon_lg:
                user32.SendMessageW(hwnd, WM_SETICON, 1, hicon_lg)

        GWL_EXSTYLE = -20
        WS_EX_APPWINDOW = 0x00040000
        WS_EX_TOOLWINDOW = 0x00000080
        SW_HIDE = 0
        SW_SHOW = 5
        SWP_FLAGS = 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020  # NOSIZE|NOMOVE|NOZORDER|NOACTIVATE|FRAMECHANGED

        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        new_style = (style & ~WS_EX_TOOLWINDOW) | WS_EX_APPWINDOW
        if new_style != style:
            user32.ShowWindow(hwnd, SW_HIDE)
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_style)
            user32.ShowWindow(hwnd, SW_SHOW)
            user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, SWP_FLAGS)
    except Exception:
        pass


class TypingPetsApp:
    """Floating minimalist white-black-gray keyboard & pet companion widget."""

    def __init__(self) -> None:
        self.dpi_scale = _enable_dpi_awareness()
        self.engine = PetEngine(SAVE_PATH)
        self.tracker = GlobalInputTracker()
        self.atlas = SpriteAtlas()
        self.sfx = CozySoundFX()

        self.root = tk.Tk()
        self.root.title("Typing Pets")
        self.root.overrideredirect(True)
        self.root.configure(bg=TRANSPARENT_KEY)
        self.root.wm_attributes("-transparentcolor", TRANSPARENT_KEY)
        self.root.wm_attributes("-topmost", self.engine.always_on_top)
        self.root.wm_attributes("-alpha", self.engine.opacity)
        self._tk_window_icon: ImageTk.PhotoImage | None = None
        if ICON_PATH.exists():
            try:
                self.root.iconbitmap(default=str(ICON_PATH))
                with Image.open(ICON_PATH) as ico_img:
                    self._tk_window_icon = ImageTk.PhotoImage(ico_img.resize((32, 32), Image.Resampling.NEAREST))
                    self.root.iconphoto(True, self._tk_window_icon)
            except Exception:
                pass

        fams = set(tkfont.families())
        self.font_ui = "Rubik" if "Rubik" in fams else ("Segoe UI" if "Segoe UI" in fams else "Arial")
        self.font_mono = "Cascadia Mono" if "Cascadia Mono" in fams else ("Consolas" if "Consolas" in fams else "Courier New")
        self._pil_ui_font_path = _find_pil_font_path(prefer_mono=False)
        self._pil_mono_font_path = _find_pil_font_path(prefer_mono=True)
        self._pil_font_cache: dict[tuple[str | None, int], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}

        self.minimized = False
        self.drawer_window: tk.Toplevel | None = None
        self.active_drawer: str | None = None
        self._stats_subtab: str = "summary"
        self._heatmap_mode: str = "today"
        self._selected_key_id: str = self.engine.daily_key_id
        self._last_seen_date: str = self.engine.stats.today_date
        self._drag_offset = (0, 0)
        self._drag_moved = False
        self._last_save_elapsed = 0.0
        self._anim_time = 0.0
        self._last_loop_ts = time.perf_counter()
        self._last_dot_col = ""
        self._last_focus_text = ""
        self._tk_scene_img: ImageTk.PhotoImage | None = None
        self._tk_badge_img: ImageTk.PhotoImage | None = None
        self._tk_pet_icons: dict[tuple[str, int, int], ImageTk.PhotoImage] = {}

        # Precompute key rects & centers in logical 1x scene coordinates
        self.key_rects: dict[str, tuple[float, float, float, float]] = {}
        self.key_centers: dict[str, tuple[float, float]] = {}
        for slot in KEY_SLOTS:
            x1 = KEY_ORIGIN_X + slot.x_units * KEY_UNIT_W + 1
            y1 = KEY_ORIGIN_Y + slot.row * KEY_ROW_H + 1
            x2 = KEY_ORIGIN_X + (slot.x_units + slot.width_units) * KEY_UNIT_W - 1
            y2 = y1 + KEY_ROW_H - 2
            self.key_rects[slot.key_id] = (x1, y1, x2, y2)
            self.key_centers[slot.key_id] = ((x1 + x2) / 2.0, (y1 + y2) / 2.0)

        self._base_scene_cache: dict[tuple[int, int], Image.Image] = {}
        self._fitted_key_font_cache: dict[tuple[str, int, int, int, int], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}
        self._static_key_cache: dict[tuple[str, int, int, int], tuple[Image.Image, int, int]] = {}
        self._kb_layer_cache: tuple[int, int, tuple[int, ...], Image.Image] | None = None
        self._scaled_pet_cache: dict[tuple[str, str, int, int, int], Image.Image] = {}
        self._scaled_prop_cache: dict[tuple[str, int, int], Image.Image] = {}

        self._build_ui()
        self._refresh_scene_image()
        self._place_window()
        _enable_taskbar_icon(self.root, ICON_PATH if ICON_PATH.exists() else None)

        self.tray = WindowsTrayIcon(
            tooltip="Typing Pets",
            icon_path=ICON_PATH if ICON_PATH.exists() else None,
            on_activate=lambda: self.root.after(0, self._bring_to_front),
            menu_items=[
                ("Show / Restore", lambda: self.root.after(0, self._bring_to_front)),
                ("Stats", lambda: self.root.after(0, lambda: self._tray_open_drawer("stats"))),
                ("Pets", lambda: self.root.after(0, lambda: self._tray_open_drawer("pets"))),
                ("Settings", lambda: self.root.after(0, lambda: self._tray_open_drawer("settings"))),
                ("Snap to Corner", lambda: self.root.after(0, self.snap_to_corner)),
                None,
                ("Quit", lambda: self.root.after(0, self.quit_app)),
            ],
        )
        self.tray.start()

        self.tracker.start()
        if not self.tracker.hook_active:
            self.engine.push_toast("Input hook warning: idle mode only", 4.0)

        self.root.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.root.after(TICK_MS, self._loop)

    def _get_pil_font(self, size: int, *, mono: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        path = self._pil_mono_font_path if mono else self._pil_ui_font_path
        key = (path, max(6, size))
        if key not in self._pil_font_cache:
            if path:
                try:
                    self._pil_font_cache[key] = ImageFont.truetype(path, key[1])
                except OSError:
                    self._pil_font_cache[key] = ImageFont.load_default()
            else:
                self._pil_font_cache[key] = ImageFont.load_default()
        return self._pil_font_cache[key]

    def _effective_scale(self) -> float:
        return self.dpi_scale * self.engine.ui_scale_pref

    def _target_scene_size(self) -> tuple[int, int]:
        sc = self._effective_scale()
        return int(round(SCENE_W * sc)), int(round(SCENE_H * sc))

    def _refresh_scene_image(self) -> None:
        if not self.minimized:
            scene_img = self._render_scene()
            if (
                self._tk_scene_img is not None
                and self._tk_scene_img.width() == scene_img.width
                and self._tk_scene_img.height() == scene_img.height
            ):
                self._tk_scene_img.paste(scene_img)
            else:
                self._tk_scene_img = ImageTk.PhotoImage(scene_img)
                self.scene_label.configure(image=self._tk_scene_img)

    def _pet_sprite(self, pet_id: str, frame: str = "idle", facing: int = 1) -> Image.Image:
        pdef = PET_CATALOG[pet_id]
        if pdef.kind == "chicken":
            return self.atlas.chicken[(frame, facing)]
        if pdef.kind == "dog":
            return self.atlas.dogs[(pet_id, frame, facing)]
        return self.atlas.bonus_animals[(pet_id, frame, facing)]

    def _build_ui(self) -> None:
        self.container = tk.Frame(self.root, bg=TRANSPARENT_KEY)
        self.container.pack(fill="both", expand=True)

        self.main_frame = tk.Frame(self.container, bg=TRANSPARENT_KEY)
        self.main_frame.pack(fill="both", expand=True)

        self.scene_label = tk.Label(self.main_frame, bg=TRANSPARENT_KEY, bd=0, cursor="hand2")
        self.scene_label.pack()
        self.scene_label.bind("<ButtonPress-1>", self._on_scene_press)
        self.scene_label.bind("<B1-Motion>", self._on_drag)
        self.scene_label.bind("<ButtonRelease-1>", self._on_scene_release)
        self.scene_label.bind("<Double-Button-1>", lambda _e: self.snap_to_corner())

        # Monochrome dark footer bar showing the active Focus Pet + quick controls
        self.footer = tk.Frame(
            self.main_frame,
            bg=BG_BAR,
            highlightbackground=BG_BAR_BORDER,
            highlightthickness=2,
            height=29,
        )
        self.footer.pack(fill="x", padx=8, pady=(0, 2))
        self.footer.pack_propagate(False)

        self.dot_lbl = tk.Label(self.footer, text="●", fg="#a1a1aa", bg=BG_BAR, font=(self.font_mono, 8, "bold"))
        self.dot_lbl.pack(side="left", padx=(6, 4))

        self.focus_pet_lbl = tk.Label(
            self.footer,
            text="Snowball ♥ 0",
            fg=TEXT_LIGHT,
            bg=BG_BAR,
            font=(self.font_mono, 8, "bold"),
        )
        self.focus_pet_lbl.pack(side="left")

        ui_btn = {
            "bg": BG_BAR_BTN,
            "fg": BAR_BTN_FG,
            "activebackground": BG_BAR_BTN_ACTIVE,
            "activeforeground": BAR_BTN_FG,
            "bd": 0,
            "font": (self.font_ui, 8, "bold"),
            "cursor": "hand2",
            "padx": 5,
            "pady": 1,
        }
        sym_btn = {
            **ui_btn,
            "font": (self.font_mono, 8, "bold"),
            "padx": 4,
        }
        tk.Button(
            self.footer,
            text="Switch",
            command=lambda: self.engine.push_toast(self.engine.cycle_focus_pet(), 1.8),
            **ui_btn,
        ).pack(side="left", padx=(5, 0), pady=2)

        tk.Button(self.footer, text="✕", command=self.quit_app, **sym_btn).pack(side="right", padx=(2, 4), pady=2)
        tk.Button(self.footer, text="—", command=self._toggle_minimize, **sym_btn).pack(side="right", padx=2, pady=2)
        self.pause_btn = tk.Button(self.footer, text="⏸", command=self._toggle_pause, **sym_btn)
        self.pause_btn.pack(side="right", padx=2, pady=2)
        tk.Button(self.footer, text="Gear", command=lambda: self._toggle_drawer("settings"), **ui_btn).pack(
            side="right", padx=2, pady=2
        )
        tk.Button(self.footer, text="Pets", command=lambda: self._toggle_drawer("pets"), **ui_btn).pack(
            side="right", padx=2, pady=2
        )
        tk.Button(self.footer, text="Stats", command=lambda: self._toggle_drawer("stats"), **ui_btn).pack(
            side="right", padx=2, pady=2
        )

        for w in (self.footer, self.dot_lbl, self.focus_pet_lbl):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._on_drag)
            w.bind("<ButtonRelease-1>", self._end_drag)

        # Minimized corner badge
        self.badge_frame = tk.Frame(self.container, bg=TRANSPARENT_KEY)
        self.badge_btn = tk.Label(self.badge_frame, bg=TRANSPARENT_KEY, cursor="hand2")
        self.badge_btn.pack()
        self.badge_btn.bind("<ButtonPress-1>", self._start_drag)
        self.badge_btn.bind("<B1-Motion>", self._on_drag)
        self.badge_btn.bind("<ButtonRelease-1>", self._end_drag_badge)
        self._build_badge_image()

    def _build_badge_image(self) -> None:
        size = int(42 * self.dpi_scale)
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        chick = self.atlas.chicken[("idle", 1)]
        scale = min((size - 4) / chick.width, (size - 4) / chick.height)
        cw = max(1, int(round(chick.width * scale)))
        ch = max(1, int(round(chick.height * scale)))
        chick_scaled = chick.resize((cw, ch), Image.Resampling.NEAREST)
        img.alpha_composite(chick_scaled, ((size - cw) // 2, (size - ch) // 2))
        self._tk_badge_img = ImageTk.PhotoImage(img)
        self.badge_btn.configure(image=self._tk_badge_img)

    def _place_window(self) -> None:
        self.root.update_idletasks()
        if self.engine.window_pos is not None:
            x, y = self.engine.window_pos
            l, t, r, b = _get_work_area()
            w = max(self.root.winfo_reqwidth(), self._target_scene_size()[0])
            h = max(self.root.winfo_reqheight(), self._target_scene_size()[1] + 31)
            x = max(l, min(r - w, x))
            y = max(t, min(b - h, y))
            self.root.geometry(f"+{x}+{y}")
        else:
            self.snap_to_corner()

    def snap_to_corner(self) -> None:
        self.root.update_idletasks()
        l, t, r, b = _get_work_area()
        if self.minimized:
            w = self.root.winfo_reqwidth()
            h = self.root.winfo_reqheight()
        else:
            sw, sh = self._target_scene_size()
            w = max(sw, self.root.winfo_reqwidth())
            h = max(sh + 31, self.root.winfo_reqheight())
        margin = int(12 * self.dpi_scale)
        x = max(l, r - w - margin)
        y = max(t, b - h - margin)
        self.root.geometry(f"+{x}+{y}")
        self.engine.window_pos = (x, y)
        self._reposition_drawer()

    def _set_widget_scale(self, scale_val: float) -> None:
        self.engine.ui_scale_pref = scale_val
        self._refresh_scene_image()
        self.root.update_idletasks()
        self.root.update()
        # Keep window inside work area around its current left edge
        l, t, r, b = _get_work_area()
        sw, sh = self._target_scene_size()
        w = max(sw, self.root.winfo_reqwidth())
        h = max(sh + 31, self.root.winfo_reqheight())
        cur_x = self.root.winfo_x()
        cur_y = self.root.winfo_y()
        nx = max(l, min(r - w, cur_x))
        ny = max(t, min(b - h, cur_y))
        self.root.geometry(f"+{nx}+{ny}")
        self.engine.window_pos = (nx, ny)
        self.root.update_idletasks()
        self._open_drawer("settings")

    def _start_drag(self, event: tk.Event) -> None:
        self._drag_moved = False
        self._drag_offset = (event.x_root - self.root.winfo_x(), event.y_root - self.root.winfo_y())

    def _on_drag(self, event: tk.Event) -> None:
        if abs(event.x_root - self.root.winfo_x() - self._drag_offset[0]) > 3 or abs(
            event.y_root - self.root.winfo_y() - self._drag_offset[1]
        ) > 3:
            self._drag_moved = True
        nx = event.x_root - self._drag_offset[0]
        ny = event.y_root - self._drag_offset[1]
        self.root.geometry(f"+{nx}+{ny}")
        self._reposition_drawer()

    def _end_drag(self, _event: tk.Event) -> None:
        self.engine.window_pos = (self.root.winfo_x(), self.root.winfo_y())

    def _end_drag_badge(self, _event: tk.Event) -> None:
        self.engine.window_pos = (self.root.winfo_x(), self.root.winfo_y())
        if not self._drag_moved:
            self._toggle_minimize()

    def _on_scene_press(self, event: tk.Event) -> None:
        self._start_drag(event)

    def _on_scene_release(self, event: tk.Event) -> None:
        self.engine.window_pos = (self.root.winfo_x(), self.root.winfo_y())
        if self._drag_moved:
            return

        w, h = self._target_scene_size()
        sx = (event.x / max(1, w)) * SCENE_W
        sy = (event.y / max(1, h)) * SCENE_H

        # Clicking a keycap triggers bounce + shows today/all-time press count (no chime)
        for slot in KEY_SLOTS:
            x1, y1, x2, y2 = self.key_rects[slot.key_id]
            if x1 <= sx <= x2 and y1 <= sy <= y2:
                self.engine.keys[slot.key_id].bounce_timer = 0.30
                t_cnt = self.engine.today_key_totals.get(slot.key_id, 0)
                a_cnt = self.engine.key_totals.get(slot.key_id, 0)
                self.engine.push_toast(f"Key [{slot.label}] Today: {t_cnt:,}  All: {a_cnt:,}", 1.8)
                return

    def _toggle_pause(self) -> None:
        self.tracker.paused = not self.tracker.paused
        self.pause_btn.configure(text="▶" if self.tracker.paused else "⏸")
        self.engine.push_toast("Tracking paused" if self.tracker.paused else "Tracking resumed!", 1.8)

    def _toggle_minimize(self) -> None:
        self.minimized = not self.minimized
        if self.minimized:
            self._close_drawer()
            self.main_frame.pack_forget()
            self.badge_frame.pack(fill="both", expand=True)
        else:
            self.badge_frame.pack_forget()
            self.main_frame.pack(fill="both", expand=True)
            self._refresh_scene_image()
        self.snap_to_corner()

    def _close_drawer(self) -> None:
        if self.drawer_window is not None:
            try:
                self.drawer_window.destroy()
            except Exception:
                pass
            self.drawer_window = None
        self.active_drawer = None

    def _toggle_drawer(self, kind: str) -> None:
        if self.active_drawer == kind and self.drawer_window is not None:
            self._close_drawer()
            return
        self._open_drawer(kind)

    def _open_drawer(self, kind: str) -> None:
        self._close_drawer()
        self.active_drawer = kind

        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.configure(bg=BORDER_DARK)
        win.wm_attributes("-topmost", self.engine.always_on_top)
        win.wm_attributes("-alpha", max(0.95, self.engine.opacity))
        self.drawer_window = win

        bezel = tk.Frame(win, bg=BG_CARD_ALT, padx=2, pady=2)
        bezel.pack(fill="both", expand=True, padx=2, pady=2)

        inner = tk.Frame(bezel, bg=BG_WHITE, padx=10, pady=8, highlightbackground=BORDER_DARK, highlightthickness=1)
        inner.pack(fill="both", expand=True)

        hdr = tk.Frame(inner, bg=BG_BAR, padx=8, pady=5)
        hdr.pack(fill="x", pady=(0, 8))
        titles = {
            "stats": "STATS & HEATMAP",
            "pets": "PETS",
            "settings": "SETTINGS",
        }
        tk.Label(
            hdr,
            text=titles.get(kind, kind.upper()),
            bg=BG_BAR,
            fg=TEXT_LIGHT,
            font=(self.font_ui, 9, "bold"),
        ).pack(side="left")
        tk.Button(
            hdr,
            text="✕",
            command=self._close_drawer,
            bg=BG_BAR_BTN,
            fg=BAR_BTN_FG,
            activebackground=BG_BAR_BTN_ACTIVE,
            bd=0,
            padx=5,
            pady=0,
            cursor="hand2",
            font=(self.font_mono, 8, "bold"),
        ).pack(side="right")

        body = tk.Frame(inner, bg=BG_WHITE)
        body.pack(fill="both", expand=True)

        if kind == "stats":
            self._populate_stats_drawer(body)
        elif kind == "pets":
            self._populate_pets_drawer(body)
        elif kind == "settings":
            self._populate_settings_drawer(body)

        self._reposition_drawer()

    def _reposition_drawer(self) -> None:
        if self.drawer_window is None:
            return
        self.root.update_idletasks()
        self.drawer_window.update_idletasks()
        l, t, r, b = _get_work_area()
        dw = self.drawer_window.winfo_reqwidth()
        dh = self.drawer_window.winfo_reqheight()
        rx = self.root.winfo_x()
        ry = self.root.winfo_y()
        rh = self.root.winfo_height()

        # Left-align drawer with the keyboard widget (clamped to work area)
        x = max(l + 6, min(r - dw - 6, rx))
        y = ry - dh - 8
        if y < t + 6:
            y = min(b - dh - 6, ry + rh + 8)
        self.drawer_window.geometry(f"+{x}+{y}")

    def _get_pet_icon(self, pet_id: str, w: int = 24, h: int = 18) -> ImageTk.PhotoImage:
        key = (pet_id, w, h)
        if key not in self._tk_pet_icons:
            raw = self._pet_sprite(pet_id, "idle", 1)
            icon = raw.resize((w, h), Image.Resampling.NEAREST)
            self._tk_pet_icons[key] = ImageTk.PhotoImage(icon)
        return self._tk_pet_icons[key]

    def _pixel_button(
        self,
        parent: tk.Widget,
        text: str,
        command: object,
        *,
        bg: str,
        fg: str,
        border: str = BORDER_DARK,
        font: tuple[str, ...] | None = None,
        padx: int = 8,
        pady: int = 3,
    ) -> tk.Frame:
        frame = tk.Frame(parent, bg=border, padx=2, pady=2)
        tk.Button(
            frame,
            text=text,
            command=command,  # type: ignore[arg-type]
            bg=bg,
            fg=fg,
            activebackground=bg,
            activeforeground=fg,
            bd=0,
            padx=padx,
            pady=pady,
            cursor="hand2",
            font=font or (self.font_ui, 8, "bold"),
        ).pack(fill="both", expand=True)
        return frame

    def _populate_stats_drawer(self, parent: tk.Frame) -> None:
        tab_bar = tk.Frame(parent, bg=BG_WHITE)
        tab_bar.pack(fill="x", pady=(0, 8))

        for sub_id, label in (
            ("summary", "SUMMARY & TOP 3"),
            ("keys", "KEY HEATMAP"),
        ):
            active = self._stats_subtab == sub_id
            self._pixel_button(
                tab_bar,
                label,
                lambda s=sub_id: (setattr(self, "_stats_subtab", s), self._open_drawer("stats")),
                bg=ACCENT_BLACK if active else BG_CARD_ALT,
                fg=TEXT_LIGHT if active else TEXT_BLACK,
                border=BORDER_DARK,
                font=(self.font_ui, 8, "bold"),
                padx=10,
                pady=3,
            ).pack(side="left", padx=(0, 6))

        st = self.engine.stats
        if self._stats_subtab == "summary":
            tk.Label(
                parent,
                text="TOP 3 BELOVED PETS",
                bg=BG_WHITE,
                fg=TEXT_BLACK,
                font=(self.font_ui, 8, "bold"),
            ).pack(anchor="w", pady=(0, 4))

            top_box = tk.Frame(parent, bg=BG_WHITE)
            top_box.pack(fill="x", pady=(0, 8))
            medals = ("#1", "#2", "#3")
            for idx, (pdef, score) in enumerate(self.engine.top_liked_pets(3)):
                card_wrap = tk.Frame(top_box, bg=BORDER_DARK, padx=2, pady=2)
                card_wrap.pack(side="left", fill="both", expand=True, padx=(0 if idx == 0 else 6, 0))

                card = tk.Frame(card_wrap, bg=BG_CARD, padx=10, pady=6)
                card.pack(fill="both", expand=True)

                top_line = tk.Frame(card, bg=BG_CARD)
                top_line.pack(fill="x")
                tk.Label(
                    top_line,
                    text=medals[idx],
                    bg=BG_CARD,
                    fg=TEXT_BLACK,
                    font=(self.font_mono, 8, "bold"),
                ).pack(side="left")
                hearts_n = min(5, max(1, int(score // 15) + (1 if score > 0 else 0)))
                tk.Label(
                    top_line,
                    text="♥" * hearts_n if score > 0 else "♡",
                    bg=BG_CARD,
                    fg=TEXT_BLACK if score > 0 else TEXT_MUTED,
                    font=(self.font_mono, 8, "bold"),
                ).pack(side="right")

                tk.Label(card, image=self._get_pet_icon(pdef.id, 32, 22), bg=BG_CARD).pack(pady=(4, 3))
                tk.Label(card, text=pdef.name, bg=BG_CARD, fg=TEXT_BLACK, font=(self.font_ui, 8, "bold")).pack()
                tk.Label(
                    card,
                    text=pdef.species,
                    bg=BG_CARD,
                    fg=TEXT_MUTED,
                    font=(self.font_ui, 7),
                ).pack()
                tk.Label(
                    card,
                    text=f"♥ {int(score)} pts",
                    bg=BG_CARD,
                    fg=TEXT_BLACK,
                    font=(self.font_mono, 8, "bold"),
                ).pack(pady=(3, 0))

            act_wrap = tk.Frame(parent, bg=BORDER_DARK, padx=2, pady=2)
            act_wrap.pack(fill="x")
            act_box = tk.Frame(act_wrap, bg=BG_CARD, padx=10, pady=6)
            act_box.pack(fill="x")
            tk.Label(act_box, text="TYPING", bg=BG_CARD, fg=TEXT_MUTED, font=(self.font_ui, 8, "bold")).pack(side="left")
            tk.Label(
                act_box,
                text=f"Today: {st.today_keys:,}  |  All-Time: {st.total_keys:,}",
                bg=BG_CARD,
                fg=TEXT_BLACK,
                font=(self.font_mono, 8, "bold"),
            ).pack(side="right")

        else:
            hm_hdr = tk.Frame(parent, bg=BG_WHITE)
            hm_hdr.pack(fill="x", pady=(0, 6))
            tk.Label(
                hm_hdr,
                text="PER-KEY COUNTS",
                bg=BG_WHITE,
                fg=TEXT_BLACK,
                font=(self.font_ui, 8, "bold"),
            ).pack(side="left")
            for mode_id, mlabel in (("all", "ALL-TIME"), ("today", "TODAY")):
                act = self._heatmap_mode == mode_id
                self._pixel_button(
                    hm_hdr,
                    mlabel,
                    lambda m=mode_id: (setattr(self, "_heatmap_mode", m), self._open_drawer("stats")),
                    bg=ACCENT_BLACK if act else BG_CARD_ALT,
                    fg=TEXT_LIGHT if act else TEXT_BLACK,
                    border=BORDER_DARK,
                    font=(self.font_ui, 7, "bold"),
                    padx=8,
                    pady=2,
                ).pack(side="right", padx=(4, 0))

            counts = self.engine.today_key_totals if self._heatmap_mode == "today" else self.engine.key_totals
            max_cnt = max(1, max((counts.get(s.key_id, 0) for s in KEY_SLOTS), default=1))

            kb_wrap = tk.Frame(parent, bg=BORDER_DARK, padx=2, pady=2)
            kb_wrap.pack(fill="x")
            kb_box = tk.Frame(kb_wrap, bg=BG_CARD_ALT, padx=6, pady=6)
            kb_box.pack(fill="x")
            unit_w = 29
            row_h = 26
            canvas = tk.Canvas(
                kb_box,
                width=int(15 * unit_w),
                height=int(5 * row_h),
                bg=BG_CARD_ALT,
                highlightthickness=0,
            )
            canvas.pack()

            def _select_hm_key(kid: str) -> None:
                self._selected_key_id = kid
                self._open_drawer("stats")

            for slot in KEY_SLOTS:
                x1 = int(slot.x_units * unit_w) + 1
                y1 = int(slot.row * row_h) + 1
                x2 = int((slot.x_units + slot.width_units) * unit_w) - 1
                y2 = y1 + row_h - 2
                c_val = counts.get(slot.key_id, 0)
                ratio = c_val / max_cnt if c_val > 0 else 0.0
                if c_val == 0:
                    fill_col = "#ffffff"
                    txt_col = "#52525b"
                elif ratio < 0.25:
                    fill_col = "#d4d4d8"
                    txt_col = "#18181b"
                elif ratio < 0.60:
                    fill_col = "#71717a"
                    txt_col = "#ffffff"
                else:
                    fill_col = "#18181b"
                    txt_col = "#ffffff"

                is_sel = slot.key_id == self._selected_key_id
                outline_col = ACCENT_ORANGE if is_sel else "#3f3f46"
                rect_id = canvas.create_rectangle(
                    x1,
                    y1,
                    x2,
                    y2,
                    fill=fill_col,
                    outline=outline_col,
                    width=2 if is_sel else 1,
                )
                cell_w = x2 - x1
                cx = (x1 + x2) // 2
                cy = (y1 + y2) // 2
                if cell_w >= 26 and c_val > 0:
                    txt_id = canvas.create_text(
                        cx,
                        cy - 5,
                        text=slot.label,
                        fill=txt_col,
                        font=(self.font_mono, 7, "bold"),
                    )
                    cnt_id = canvas.create_text(
                        cx,
                        cy + 6,
                        text=_format_compact_count(c_val),
                        fill=txt_col,
                        font=(self.font_mono, 6, "bold"),
                    )
                    items = (rect_id, txt_id, cnt_id)
                else:
                    txt_id = canvas.create_text(
                        cx,
                        cy,
                        text=slot.label,
                        fill=txt_col,
                        font=(self.font_mono, 7, "bold"),
                    )
                    items = (rect_id, txt_id)

                for item in items:
                    canvas.tag_bind(item, "<Button-1>", lambda _e, k=slot.key_id: _select_hm_key(k))

    def _populate_pets_drawer(self, parent: tk.Frame) -> None:
        focus_def = PET_CATALOG[self.engine.focus_pet_id]
        tk.Label(
            parent,
            text=f"Pleasing: {focus_def.name}  |  Orange border = Called Out, Gray = Resting",
            bg=BG_WHITE,
            fg=TEXT_MUTED,
            font=(self.font_ui, 8),
        ).pack(anchor="w", pady=(0, 6))

        grid_frame = tk.Frame(parent, bg=BG_WHITE)
        grid_frame.pack(fill="both", expand=True)
        for col in range(5):
            grid_frame.columnconfigure(col, weight=1, uniform="pet_col")
        for row in range(2):
            grid_frame.rowconfigure(row, weight=1)

        for idx, pid in enumerate(PET_ORDER):
            r = idx // 5
            c = idx % 5
            pdef = PET_CATALOG[pid]
            active = pid in self.engine.active_pets
            is_focus = pid == self.engine.focus_pet_id
            like_pts = int(self.engine.pet_likability.get(pid, 0.0))

            cell = tk.Frame(grid_frame, bg=BG_WHITE, padx=3, pady=3)
            cell.grid(row=r, column=c, sticky="nsew")

            # Orange line around button when Called Out, Gray line when Resting
            line_col = ACCENT_ORANGE if active else BORDER_GRAY
            tile_bg = BG_ORANGE_SOFT if active else BG_CARD
            btn_frame = tk.Frame(cell, bg=line_col, padx=2, pady=2)
            btn_frame.pack(fill="x")

            tk.Button(
                btn_frame,
                image=self._get_pet_icon(pid, 34, 24),
                text=pdef.name,
                compound="top",
                command=lambda p=pid: (
                    self.engine.push_toast(self.engine.toggle_pet_active(p)[1]),
                    self._open_drawer("pets"),
                ),
                bg=tile_bg,
                fg=TEXT_BLACK if active else TEXT_MUTED,
                activebackground=tile_bg,
                activeforeground=TEXT_BLACK,
                bd=0,
                padx=4,
                pady=4,
                cursor="hand2",
                font=(self.font_ui, 8, "bold"),
            ).pack(fill="both", expand=True)

            # Focus Pet pill right underneath each tile
            focus_wrap = tk.Frame(cell, bg=BORDER_DARK if is_focus else BORDER_GRAY, padx=1, pady=1)
            focus_wrap.pack(fill="x", pady=(3, 0))
            tk.Button(
                focus_wrap,
                text=f"♥ {like_pts}" + (" ★" if is_focus else ""),
                command=lambda p=pid: (
                    self.engine.push_toast(self.engine.select_focus_pet(p)),
                    self._open_drawer("pets"),
                ),
                bg=ACCENT_BLACK if is_focus else BG_CARD_ALT,
                fg=TEXT_LIGHT if is_focus else TEXT_BLACK,
                activebackground=ACCENT_BLACK if is_focus else BG_CARD,
                bd=0,
                pady=2,
                cursor="hand2",
                font=(self.font_mono, 7, "bold"),
            ).pack(fill="x")

    def _populate_settings_drawer(self, parent: tk.Frame) -> None:
        op_var = tk.DoubleVar(value=self.engine.opacity)

        def _toggle_top() -> None:
            self.engine.always_on_top = not self.engine.always_on_top
            self.root.wm_attributes("-topmost", self.engine.always_on_top)
            if self.drawer_window is not None:
                self.drawer_window.wm_attributes("-topmost", self.engine.always_on_top)
            self._open_drawer("settings")

        def _toggle_sound() -> None:
            self.engine.sound_enabled = not self.engine.sound_enabled
            self._open_drawer("settings")

        toggles_wrap = tk.Frame(parent, bg=BORDER_DARK, padx=2, pady=2)
        toggles_wrap.pack(fill="x", pady=(0, 8))
        toggles_box = tk.Frame(toggles_wrap, bg=BG_CARD, padx=8, pady=6)
        toggles_box.pack(fill="x")

        for label, enabled, cb in (
            ("Always on top", self.engine.always_on_top, _toggle_top),
            ("Soft chimes", self.engine.sound_enabled, _toggle_sound),
        ):
            row = tk.Frame(toggles_box, bg=BG_CARD)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=label, bg=BG_CARD, fg=TEXT_BLACK, font=(self.font_ui, 8, "bold")).pack(side="left")
            self._pixel_button(
                row,
                "ON" if enabled else "OFF",
                cb,
                bg=ACCENT_BLACK if enabled else BG_CARD_ALT,
                fg=TEXT_LIGHT if enabled else TEXT_MUTED,
                border=BORDER_DARK if enabled else BORDER_GRAY,
                font=(self.font_ui, 7, "bold"),
                padx=8,
                pady=2,
            ).pack(side="right")

        size_wrap = tk.Frame(parent, bg=BORDER_DARK, padx=2, pady=2)
        size_wrap.pack(fill="x", pady=(0, 8))
        size_box = tk.Frame(size_wrap, bg=BG_CARD, padx=8, pady=6)
        size_box.pack(fill="x")

        s_row = tk.Frame(size_box, bg=BG_CARD)
        s_row.pack(fill="x", pady=(0, 6))
        tk.Label(s_row, text="Widget Size", bg=BG_CARD, fg=TEXT_BLACK, font=(self.font_ui, 8, "bold")).pack(side="left")
        for sc_val, slabel in ((1.18, "Large"), (1.0, "Medium"), (0.85, "Small")):
            act = abs(self.engine.ui_scale_pref - sc_val) < 0.05
            self._pixel_button(
                s_row,
                slabel,
                lambda v=sc_val: self._set_widget_scale(v),
                bg=ACCENT_BLACK if act else BG_CARD_ALT,
                fg=TEXT_LIGHT if act else TEXT_BLACK,
                border=BORDER_DARK,
                font=(self.font_ui, 7, "bold"),
                padx=7,
                pady=2,
            ).pack(side="right", padx=(4, 0))

        heat_row = tk.Frame(size_box, bg=BG_CARD)
        heat_row.pack(fill="x", pady=(0, 6))
        tk.Label(heat_row, text="Orange Speed", bg=BG_CARD, fg=TEXT_BLACK, font=(self.font_ui, 8, "bold")).pack(
            side="left"
        )
        for sp_id, sp_label in (("fast", "3 Fast"), ("medium", "2 Med"), ("slow", "1 Slow")):
            act = self.engine.orange_speed == sp_id
            self._pixel_button(
                heat_row,
                sp_label,
                lambda s=sp_id: (setattr(self.engine, "orange_speed", s), self._open_drawer("settings")),
                bg=ACCENT_BLACK if act else BG_CARD_ALT,
                fg=TEXT_LIGHT if act else TEXT_BLACK,
                border=BORDER_DARK,
                font=(self.font_ui, 7, "bold"),
                padx=6,
                pady=2,
            ).pack(side="right", padx=(4, 0))

        op_row = tk.Frame(size_box, bg=BG_CARD)
        op_row.pack(fill="x")
        tk.Label(op_row, text="Opacity", bg=BG_CARD, fg=TEXT_BLACK, font=(self.font_ui, 8, "bold")).pack(side="left")
        op_val_lbl = tk.Label(
            op_row,
            text=f"{int(round(self.engine.opacity * 100))}%",
            bg=BG_CARD,
            fg=TEXT_BLACK,
            font=(self.font_mono, 8, "bold"),
            width=4,
        )
        op_val_lbl.pack(side="right")
        tk.Scale(
            op_row,
            from_=0.65,
            to=1.0,
            resolution=0.02,
            orient="horizontal",
            variable=op_var,
            command=lambda val: (
                setattr(self.engine, "opacity", float(val)),
                self.root.wm_attributes("-alpha", float(val)),
                op_val_lbl.configure(text=f"{int(round(float(val) * 100))}%"),
            ),
            showvalue=False,
            bg=BG_CARD,
            troughcolor=BG_CARD_ALT,
            activebackground=ACCENT_BLACK,
            highlightthickness=0,
            bd=0,
            length=130,
        ).pack(side="right", padx=(6, 4))

        tk.Label(
            parent,
            text="Orange accelerates as you type on a key, then fades back to white.",
            bg=BG_WHITE,
            fg=TEXT_MUTED,
            font=(self.font_ui, 7),
        ).pack(anchor="w", pady=(0, 8))

        btn_row = tk.Frame(parent, bg=BG_WHITE)
        btn_row.pack(fill="x")
        self._pixel_button(
            btn_row,
            "Snap Corner",
            self.snap_to_corner,
            bg=BG_CARD_ALT,
            fg=TEXT_BLACK,
            border=BORDER_DARK,
            font=(self.font_ui, 8, "bold"),
            padx=8,
            pady=2,
        ).pack(side="left")
        self._pixel_button(
            btn_row,
            "Save Now",
            lambda: (self.engine.save(), self.engine.push_toast("Saved!")),
            bg=ACCENT_BLACK,
            fg=TEXT_LIGHT,
            border=BORDER_DARK,
            font=(self.font_ui, 8, "bold"),
            padx=10,
            pady=2,
        ).pack(side="right")

    def _get_base_scene(self, target_w: int, target_h: int) -> Image.Image:
        """Build cached native-DPI white-black-gray minimalist desk background."""
        cached = self._base_scene_cache.get((target_w, target_h))
        if cached is not None:
            return cached

        sc_x = target_w / SCENE_W
        sc_y = target_h / SCENE_H
        bg = Image.new("RGBA", (target_w, target_h), (1, 2, 3, 255))
        d = ImageDraw.Draw(bg, "RGBA")

        # Main rounded card (light gray surface, crisp black/charcoal frame)
        d.rounded_rectangle(
            (round(4 * sc_x), round(4 * sc_y), target_w - round(4 * sc_x), target_h - round(4 * sc_y)),
            radius=max(6, round(12 * sc_x)),
            fill="#f4f4f5",
            outline="#18181b",
            width=max(2, round(2 * sc_x)),
        )

        # Recessed neutral gray keyboard tray
        d.rounded_rectangle(
            (round(12 * sc_x), round(10 * sc_y), target_w - round(12 * sc_x), round(150 * sc_y)),
            radius=max(4, round(8 * sc_x)),
            fill="#d8d8de",
            outline="#c4c4cc",
            width=max(1, round(sc_x)),
        )

        self._base_scene_cache[(target_w, target_h)] = bg
        return bg

    def _fit_key_font(
        self,
        draw: ImageDraw.ImageDraw,
        key_id: str,
        label: str,
        max_w: float,
        max_h: float,
        sc: float,
        target_w: int,
        target_h: int,
    ) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        cache_key = (key_id, round(max_w), round(max_h), target_w, target_h)
        cached = self._fitted_key_font_cache.get(cache_key)
        if cached is not None:
            return cached

        is_single = len(label) == 1
        mono = not label.isalnum()
        if is_single:
            start_px = round(14 * sc)
        elif len(label) == 2:
            start_px = round(11 * sc)
        else:
            start_px = round(10.5 * sc)
        min_px = max(7, round(6.5 * sc))
        chosen: ImageFont.FreeTypeFont | ImageFont.ImageFont | None = None
        for px in range(max(min_px, start_px), min_px - 1, -1):
            font = self._get_pil_font(px, mono=mono)
            bbox = draw.textbbox((0, 0), label, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            if tw <= max_w and th <= max_h:
                chosen = font
                break
        if chosen is None:
            chosen = self._get_pil_font(min_px, mono=mono)
        self._fitted_key_font_cache[cache_key] = chosen
        return chosen

    def _draw_keycap(
        self,
        d: ImageDraw.ImageDraw,
        slot_key_id: str,
        label: str,
        bx1: float,
        by1: float,
        bx2: float,
        by2: float,
        squash: float,
        heat: float,
        sc: float,
        target_w: int,
        target_h: int,
    ) -> None:
        base_fill = "#f7f7f8"
        base_hi = "#ffffff"
        base_edge = "#27272a"
        base_skirt = "#c4c4c8"
        orange_fill = "#ff9642"
        orange_hi = "#ffc085"
        orange_edge = "#6e3107"
        orange_skirt = "#c96518"

        x1 = (bx1 - squash * 2.8) * sc
        x2 = (bx2 + squash * 2.8) * sc
        base_y2 = (by2 + max(0.0, squash) * 0.8) * sc
        skirt_h = max(1.5, 4.0 - squash * 2.5) * sc
        top_y1 = (by1 + squash * 3.8) * sc
        top_y2 = min(base_y2 - 1.5 * sc, base_y2 - skirt_h)
        rad = max(3, min(12, int(round((4 + abs(squash) * 4.0) * sc))))

        fill_col = _lerp_hex(base_fill, orange_fill, heat)
        hi_col = _lerp_hex(base_hi, orange_hi, heat)
        edge_col = _lerp_hex(base_edge, orange_edge, heat)
        skirt_col = _lerp_hex(base_skirt, orange_skirt, heat)
        line_w = max(1, round(sc * 0.9))

        d.rounded_rectangle((x1 + sc, top_y1 + 2 * sc, x2 + sc, base_y2 + sc), radius=rad, fill=(24, 24, 27, 55))
        d.rounded_rectangle((x1, top_y1 + 2 * sc, x2, base_y2), radius=rad, fill=skirt_col, outline=edge_col, width=line_w)
        d.rounded_rectangle((x1, top_y1, x2, top_y2), radius=rad, fill=fill_col, outline=edge_col, width=line_w)
        hi_bot = min(top_y2 - 2 * sc, top_y1 + max(2.5, 5.0 - squash * 1.2) * sc)
        d.rounded_rectangle((x1 + 2 * sc, top_y1 + sc, x2 - 2 * sc, hi_bot), radius=max(2, rad - 2), fill=hi_col)

        lbl_col = _lerp_hex("#18181b", "#3d1a04", heat)
        inner_w = max(6.0, (x2 - x1) - 4.0 * sc)
        inner_h = max(6.0, (top_y2 - top_y1) - 3.0 * sc)
        key_font = self._fit_key_font(d, slot_key_id, label, inner_w, inner_h, sc, target_w, target_h)
        d.text(((x1 + x2) / 2.0, (top_y1 + top_y2) / 2.0), label, fill=lbl_col, font=key_font, anchor="mm")

    def _get_static_keycap(
        self,
        slot_key_id: str,
        label: str,
        heat_bucket: int,
        sc: float,
        target_w: int,
        target_h: int,
    ) -> tuple[Image.Image, int, int]:
        ck = (slot_key_id, target_w, target_h, heat_bucket)
        cached = self._static_key_cache.get(ck)
        if cached is not None:
            return cached

        bx1, by1, bx2, by2 = self.key_rects[slot_key_id]
        pad = 3.0
        ox = max(0, int(math.floor((bx1 - pad) * sc)))
        oy = max(0, int(math.floor((by1 - pad) * sc)))
        pw = max(8, int(math.ceil((bx2 + pad) * sc)) - ox + 2)
        ph = max(8, int(math.ceil((by2 + pad) * sc)) - oy + 2)

        patch = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        pd = ImageDraw.Draw(patch, "RGBA")
        # Draw keycap shifted into patch local coordinates
        off_x = ox / sc
        off_y = oy / sc
        self._draw_keycap(
            pd,
            slot_key_id,
            label,
            bx1 - off_x,
            by1 - off_y,
            bx2 - off_x,
            by2 - off_y,
            0.0,
            heat_bucket / 24.0,
            sc,
            target_w,
            target_h,
        )
        res = (patch, ox, oy)
        self._static_key_cache[ck] = res
        return res

    def _get_scaled_pet(self, pet_id: str, frame: str, facing: int, target_w: int, target_h: int, sc: float) -> Image.Image:
        ck = (pet_id, frame, facing, target_w, target_h)
        cached = self._scaled_pet_cache.get(ck)
        if cached is not None:
            return cached
        sprite = self._pet_sprite(pet_id, frame, facing)
        if abs(sc - 1.0) > 0.05:
            sprite = sprite.resize(
                (max(1, round(sprite.width * sc)), max(1, round(sprite.height * sc))),
                Image.Resampling.NEAREST,
            )
        self._scaled_pet_cache[ck] = sprite
        return sprite

    def _get_scaled_prop(self, kind: str, target_w: int, target_h: int, sc: float) -> Image.Image:
        ck = (kind, target_w, target_h)
        cached = self._scaled_prop_cache.get(ck)
        if cached is not None:
            return cached
        p_img = self.atlas.props[kind]
        if abs(sc - 1.0) > 0.05:
            p_img = p_img.resize(
                (max(1, round(p_img.width * sc)), max(1, round(p_img.height * sc))),
                Image.Resampling.NEAREST,
            )
        self._scaled_prop_cache[ck] = p_img
        return p_img

    def _render_scene(self) -> Image.Image:
        target_w, target_h = self._target_scene_size()
        sc = target_w / SCENE_W

        heat_buckets = tuple(int(round(self.engine.keys[s.key_id].orange_heat * 24)) for s in KEY_SLOTS)
        bouncing_ids = {s.key_id for s in KEY_SLOTS if self.engine.keys[s.key_id].bounce_timer > 0.0}

        if not bouncing_ids:
            if (
                self._kb_layer_cache is not None
                and self._kb_layer_cache[0] == target_w
                and self._kb_layer_cache[1] == target_h
                and self._kb_layer_cache[2] == heat_buckets
            ):
                img = self._kb_layer_cache[3].copy()
            else:
                img = self._get_base_scene(target_w, target_h).copy()
                for idx, slot in enumerate(KEY_SLOTS):
                    patch, px, py = self._get_static_keycap(slot.key_id, slot.label, heat_buckets[idx], sc, target_w, target_h)
                    img.alpha_composite(patch, (px, py))
                self._kb_layer_cache = (target_w, target_h, heat_buckets, img.copy())
            d = ImageDraw.Draw(img, "RGBA")
        else:
            img = self._get_base_scene(target_w, target_h).copy()
            for idx, slot in enumerate(KEY_SLOTS):
                if slot.key_id not in bouncing_ids:
                    patch, px, py = self._get_static_keycap(slot.key_id, slot.label, heat_buckets[idx], sc, target_w, target_h)
                    img.alpha_composite(patch, (px, py))
            d = ImageDraw.Draw(img, "RGBA")
            for slot in KEY_SLOTS:
                if slot.key_id in bouncing_ids:
                    bx1, by1, bx2, by2 = self.key_rects[slot.key_id]
                    key_state = self.engine.keys[slot.key_id]
                    u = max(0.0, min(1.0, 1.0 - (key_state.bounce_timer / 0.38)))
                    env = (1.0 - u) ** 1.3
                    squash = math.sin((u + 0.06) * math.pi * 2.35) * env
                    self._draw_keycap(
                        d,
                        slot.key_id,
                        slot.label,
                        bx1,
                        by1,
                        bx2,
                        by2,
                        squash,
                        key_state.orange_heat,
                        sc,
                        target_w,
                        target_h,
                    )

        # Roaming pets, y-sorted (cached NEAREST sprites)
        for ent in sorted(self.engine.entities, key=lambda e: e.y):
            frame = (
                "idle"
                if ent.state == "happy"
                else ("walk" if ent.state == "walk" and int(ent.anim_phase) % 2 == 0 else ("sleep" if ent.state == "sleep" else "idle"))
            )
            sprite = self._get_scaled_pet(ent.pet_id, frame, ent.facing, target_w, target_h, sc)

            hop = 0.0
            if ent.state == "happy":
                hop = -abs(math.sin(ent.anim_phase * 2.2) * 5.0) * sc
            elif ent.state == "walk":
                hop = -abs(math.sin(ent.anim_phase * 2.0) * 2.0) * sc

            ex, ey = int(round(ent.x * sc)), int(round(ent.y * sc))
            d.ellipse(
                (ex - round(9 * sc), ey - round(3 * sc), ex + round(9 * sc), ey + round(3 * sc)),
                fill=(24, 24, 27, 55),
            )
            img.alpha_composite(sprite, (ex - sprite.width // 2, int(round(ey - sprite.height + hop))))

        # Typing & pet particles
        for p in self.engine.particles:
            px, py = int(round(p.x * sc)), int(round(p.y * sc))
            if p.kind in self.atlas.props:
                p_img = self._get_scaled_prop(p.kind, target_w, target_h, sc)
                img.alpha_composite(p_img, (px - p_img.width // 2, py - p_img.height // 2))

        if self.engine.toast_timer > 0 and self.engine.toast_text:
            toast_font = self._get_pil_font(max(9, round(10.5 * sc)), mono=False)
            bbox = d.textbbox((0, 0), self.engine.toast_text, font=toast_font)
            tw = min(target_w - round(32 * sc), (bbox[2] - bbox[0]) + round(20 * sc))
            tx1 = (target_w - tw) // 2
            ty1 = round(10 * sc)
            ty2 = round(30 * sc)
            d.rounded_rectangle(
                (tx1, ty1, tx1 + tw, ty2),
                radius=max(4, round(6 * sc)),
                fill=(24, 24, 27, 235),
                outline="#ff9642",
                width=max(1, round(1.5 * sc)),
            )
            d.text((target_w // 2, (ty1 + ty2) // 2), self.engine.toast_text, fill="#ffffff", font=toast_font, anchor="mm")

        return img.convert("RGB")

    def _loop(self) -> None:
        now = time.perf_counter()
        dt = min(0.1, max(0.001, now - self._last_loop_ts))
        self._last_loop_ts = now
        self._anim_time += dt

        delta = self.tracker.drain()
        self.engine.apply_input(
            delta.key_counts,
            delta.total_keys,
            key_centers=self.key_centers,
        )
        self.engine.tick(dt)

        if self.engine.stats.today_date != self._last_seen_date:
            self._last_seen_date = self.engine.stats.today_date
            self._selected_key_id = self.engine.daily_key_id

        while self.engine.pending_sounds:
            snd = self.engine.pending_sounds.pop(0)
            self.sfx.play(snd, self.engine.sound_enabled)

        self._last_save_elapsed += dt
        if self._last_save_elapsed >= SAVE_INTERVAL_SEC:
            self._last_save_elapsed = 0.0
            self.engine.save()

        if self.tracker.paused:
            dot_col = "#71717a"
        elif self.engine.typing_pulse > 0.15:
            dot_col = ACCENT_ORANGE
        else:
            dot_col = "#a1a1aa"
        if dot_col != self._last_dot_col:
            self._last_dot_col = dot_col
            self.dot_lbl.configure(fg=dot_col)

        if not self.minimized:
            fdef = PET_CATALOG[self.engine.focus_pet_id]
            like_val = int(self.engine.pet_likability.get(fdef.id, 0.0))
            focus_txt = f"{fdef.name} ♥ {like_val}"
            if focus_txt != self._last_focus_text:
                self._last_focus_text = focus_txt
                self.focus_pet_lbl.configure(text=focus_txt)
            self._refresh_scene_image()

        self.root.after(TICK_MS, self._loop)

    def _bring_to_front(self) -> None:
        if self.minimized:
            self._toggle_minimize()
        self.root.deiconify()
        _enable_taskbar_icon(self.root, ICON_PATH if ICON_PATH.exists() else None)
        self.root.lift()
        self.root.wm_attributes("-topmost", True)
        if not self.engine.always_on_top:
            self.root.after(50, lambda: self.root.wm_attributes("-topmost", False))

    def _tray_open_drawer(self, kind: str) -> None:
        self._bring_to_front()
        self._open_drawer(kind)

    def quit_app(self) -> None:
        self._close_drawer()
        self.engine.save()
        self.tracker.stop()
        if hasattr(self, "tray"):
            self.tray.stop()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    TypingPetsApp().run()
