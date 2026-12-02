# Typing Pets

![alt](./assets/demo.gif)

A floating desktop keyboard & pixel pet companion for Windows.

## Features

![alt](./assets/demo.png)


- **Minimalist White–Black–Gray Widget**:
  - Compact 60% keyboard overlay that sits cleanly in the corner of your screen with **Windows Taskbar & System Tray icon** support.
- **Per-Key Bounce & 3-Stage Accelerating Orange Warmth**:
  - Every key bounces independently with a squash-and-stretch animation when pressed.
  - Active keys smoothly warm into **orange** (progressively faster as you keep typing, with **3 speed stages**: `1 Slow`, `2 Med`, `3 Fast` in **Gear**) and fade back to white when idle.
- **10 Pixel Pets & Focus Bonding**:
  - **Pip** (*Little Chicken*), **4 Dogs** (*Snowball, Toast, Miso, Pretzel*), and **5 Friends** (*Mochi, Puddle, Baa, Yuzu, Amber*) roam across your keyboard.
  - Toggle pets between **Called Out** (orange border) and **Resting** (gray border) in the **2×5 Pets grid**, and pick one **Focus Pet** to build `♥` points as you type.
- **Stats & Per-Key Heatmap (`Stats`)**:
  - **Summary & Top 3**: View your Top 3 beloved pets alongside Today & All-Time typing totals (`Today` resets daily at local midnight).
  - **Per-Key Heatmap**: Inspect Today & All-Time independent press counts with a freshly randomized daily highlight key.

## Run from Source
```bash
pip install -r requirements.txt
python main.py
```
Or double-click `TypingPets.bat`.

## Build Standalone `.exe`
```bash
pip install pyinstaller
python build_exe.py
```
This outputs `dist/TypingPets/TypingPets.exe` (fast startup without temp extraction) with the bundled app icon (`assets/typing_pets.ico`). Pass `--onefile` (`python build_exe.py --onefile`) if you prefer a single-file bundle. When running the `.exe`, `pet_save.json` is stored next to the executable (or in `%USERPROFILE%\.typing_pets` if the folder is read-only).

## Run Tests
```bash
python -m unittest discover -s tests -v
```

## Project Layout
```text
typing-pets/
├── assets/typing_pets.ico   # App & tray/taskbar icon
├── tests/test_typing_pets.py
├── build_exe.py             # PyInstaller build script
├── input_tracker.py         # Global Windows keyboard hook (counts only)
├── keyboard_layout.py       # 60% key grid & virtual-key mapping
├── main.py                  # Desktop widget, renderer & drawers
├── pet_engine.py            # Key animation, orange warmup & pet state
├── sound_fx.py              # Optional milestone chimes
├── sprites.py               # Pixel-art pet & particle sprites
├── tray_icon.py             # Native Windows system-tray menu
├── TypingPets.bat
├── requirements.txt
├── LICENSE
└── README.md
```
