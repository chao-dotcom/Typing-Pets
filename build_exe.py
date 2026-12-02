"""Generate the app .ico asset and build a standalone TypingPets.exe via PyInstaller."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

from PIL import Image

from sprites import SpriteAtlas


ROOT_DIR = Path(__file__).resolve().parent
ASSETS_DIR = ROOT_DIR / "assets"
ICON_PATH = ASSETS_DIR / "typing_pets.ico"


def ensure_app_icon(out_path: Path = ICON_PATH) -> Path:
    """Create a crisp multi-resolution Windows .ico containing only Pip the Chicken."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    atlas = SpriteAtlas()
    chick = atlas.chicken[("idle", 1)]

    sizes = [256, 128, 64, 48, 32, 24, 16]
    layers: list[Image.Image] = []
    for sz in sizes:
        canvas = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
        margin = max(2, sz // 12)
        scale = min((sz - margin * 2) / chick.width, (sz - margin * 2) / chick.height)
        pw = max(1, int(round(chick.width * scale)))
        ph = max(1, int(round(chick.height * scale)))
        pet_scaled = chick.resize((pw, ph), Image.Resampling.NEAREST)
        canvas.alpha_composite(pet_scaled, ((sz - pw) // 2, (sz - ph) // 2))
        layers.append(canvas)

    layers[0].save(
        out_path,
        format="ICO",
        bitmap_format="bmp",
        append_images=layers[1:],
    )
    return out_path


def build_exe(onefile: bool = False) -> int:
    icon_file = ensure_app_icon()
    excludes = [
        "numpy",
        "pygame",
        "matplotlib",
        "scipy",
        "pandas",
        "PyQt5",
        "PyQt6",
        "PySide2",
        "PySide6",
        "pytest",
        "IPython",
        "unittest",
    ]
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile" if onefile else "--onedir",
        "--windowed",
        "--name",
        "TypingPets",
        "--icon",
        str(icon_file),
        "--add-data",
        f"{ASSETS_DIR};assets",
    ]
    for mod in excludes:
        cmd.extend(["--exclude-module", mod])
    cmd.append(str(ROOT_DIR / "main.py"))
    print("Running:", " ".join(cmd))
    return subprocess.call(cmd, cwd=str(ROOT_DIR))


if __name__ == "__main__":
    if "--icon-only" in sys.argv:
        path = ensure_app_icon()
        print(f"Generated icon: {path}")
    else:
        raise SystemExit(build_exe(onefile="--onefile" in sys.argv))
