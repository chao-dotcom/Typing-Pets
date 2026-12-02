"""Hand-crafted pixel-art sprites for all 12 pets and minimal UI particles."""

from __future__ import annotations

from PIL import Image


def _grid_to_image(grid: list[str], palette: dict[str, str], scale: int = 2) -> Image.Image:
    h = len(grid)
    w = len(grid[0]) if h else 0
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch != "." and ch in palette:
                color = palette[ch]
                r = int(color[1:3], 16)
                g = int(color[3:5], 16)
                b = int(color[5:7], 16)
                a = int(color[7:9], 16) if len(color) == 9 else 255
                px[x, y] = (r, g, b, a)
    if scale > 1:
        img = img.resize((w * scale, h * scale), Image.Resampling.NEAREST)
    return img


class SpriteAtlas:
    """Generates pixel-art sprites for the 10 pets and clean particles."""

    def __init__(self) -> None:
        self.chicken: dict[tuple[str, int], Image.Image] = {}
        self.dogs: dict[tuple[str, str, int], Image.Image] = {}
        self.bonus_animals: dict[tuple[str, str, int], Image.Image] = {}
        self.props: dict[str, Image.Image] = {}
        self._build_props()
        self._build_chicken()
        self._build_dogs()
        self._build_bonus_animals()

    def _build_props(self) -> None:
        # Clean monochrome + warm typing sparkle (visible on both white and orange keys)
        self.props["sparkle"] = _grid_to_image(
            ["..d..", ".dwd.", "dwowd", ".dwd.", "..d.."],
            {"d": "#3f3f46", "w": "#ffffff", "o": "#ff9642"},
            scale=2,
        )

        # Pet affection heart
        self.props["heart"] = _grid_to_image(
            [".rr..rr.", "rllrrlrr", "rrrrrrrr", ".rrrrrr.", "..rrrr..", "...rr..."],
            {"r": "#ff547d", "l": "#ffb8cb"},
            scale=2,
        )

    def _build_chicken(self) -> None:
        pal = {"b": "#ffe066", "h": "#fff6bd", "s": "#ebb02d", "e": "#2d211b", "k": "#ff8826", "c": "#ff9eb5"}
        frames = {
            "idle": [
                "....bbbb....",
                "...bhhhhb...",
                "..bhhbbebk..",
                "..bbbbcbb...",
                "..bbbbbbb...",
                "..bsssssb...",
                "...sssss....",
                "....k..k....",
            ],
            "walk": [
                "....bbbb....",
                "...bhhhhb...",
                "..bhhbbebk..",
                "..bbbbcbb...",
                "..bbbbbbb...",
                "..bsssssb...",
                "...sssss....",
                "...k....k...",
            ],
            "sleep": [
                "............",
                "....bbbb....",
                "...bhhhhb...",
                "..bhbbssbk..",
                "..bbbbbbb...",
                "..bsssssb...",
                "...sssss....",
            ],
        }
        for state_name, grid in frames.items():
            img_r = _grid_to_image(grid, pal, scale=2)
            self.chicken[(state_name, 1)] = img_r
            self.chicken[(state_name, -1)] = img_r.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    def _build_dogs(self) -> None:
        breed_specs = {
            "bichon": {
                "pal": {"w": "#ffffff", "s": "#e4ded8", "e": "#2b2220", "n": "#3d2f2b", "p": "#ffb5c8"},
                "idle": [
                    "..wwwwwww...",
                    ".wwwwwwwww..",
                    ".wwwwwewwwn.",
                    ".wwwwpwwww..",
                    "wwwwwwwwww..",
                    ".wwwwwwww...",
                    "..ww...ww...",
                    "..ss...ss...",
                ],
                "walk": [
                    "..wwwwwww...",
                    ".wwwwwwwww..",
                    ".wwwwwewwwn.",
                    ".wwwwpwwww..",
                    "wwwwwwwwww..",
                    ".wwwwwwww...",
                    ".ww.....ww..",
                    ".ss.....ss..",
                ],
                "sleep": [
                    "............",
                    ".wwwwwwww...",
                    "wwwwwwswwwn.",
                    "wwwwwwpwww..",
                    ".ssssssss...",
                ],
            },
            "corgi": {
                "pal": {"o": "#eb9642", "h": "#ffbe73", "w": "#fff9f0", "e": "#29201c", "n": "#302420"},
                "idle": [
                    "..oo...oo...",
                    "..ooh.hoo...",
                    "..ooooooo...",
                    "..oooewown..",
                    ".woowwwww...",
                    ".oowwwwww...",
                    "..wwwwwww...",
                    "...w...w....",
                ],
                "walk": [
                    "..oo...oo...",
                    "..ooh.hoo...",
                    "..ooooooo...",
                    "..oooewown..",
                    "woowwwwww...",
                    ".oowwwwww...",
                    "..wwwwwww...",
                    "..w.....w...",
                ],
                "sleep": [
                    "............",
                    "..oo..oo....",
                    "..ooooooo...",
                    ".wooswown...",
                    ".wwwwwwww...",
                ],
            },
            "shiba": {
                "pal": {"o": "#e88435", "h": "#f7b267", "w": "#fff5e6", "e": "#291e19", "n": "#291e19"},
                "idle": [
                    "...oo..oo...",
                    "...oooooo...",
                    ".o.oooewon..",
                    ".o.ooowww...",
                    ".oooooooo...",
                    "..oowwwwo...",
                    "...o...o....",
                    "...w...w....",
                ],
                "walk": [
                    "...oo..oo...",
                    "...oooooo...",
                    ".o.oooewon..",
                    ".o.ooowww...",
                    "ooooooooo...",
                    "..oowwwwo...",
                    "..o.....o...",
                    "..w.....w...",
                ],
                "sleep": [
                    "............",
                    "..oo..oo....",
                    ".oooooswon..",
                    ".ooooowww...",
                    "..wwwwwww...",
                ],
            },
            "dachshund": {
                "pal": {"b": "#7d4528", "t": "#d68d49", "e": "#211814", "n": "#211814"},
                "idle": [
                    "......bbb...",
                    ".....bbbbb..",
                    ".....bbebbn.",
                    ".b..bbbtbt..",
                    ".bbbbbbbbb..",
                    "..bbbbbbb...",
                    "..tt...tt...",
                ],
                "walk": [
                    "......bbb...",
                    ".....bbbbb..",
                    ".....bbebbn.",
                    "b...bbbtbt..",
                    ".bbbbbbbbb..",
                    "..bbbbbbb...",
                    ".tt.....tt..",
                ],
                "sleep": [
                    "............",
                    ".....bbbb...",
                    ".bbbbbsbbn..",
                    ".bbbbbbttt..",
                    "..ttttttt...",
                ],
            },
        }

        for bid, spec in breed_specs.items():
            pal = spec["pal"]
            for state_name in ("idle", "walk", "sleep"):
                img_r = _grid_to_image(spec[state_name], pal, scale=2)
                self.dogs[(bid, state_name, 1)] = img_r
                self.dogs[(bid, state_name, -1)] = img_r.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    def _build_bonus_animals(self) -> None:
        specs = {
            "bunny": {
                "pal": {"w": "#fff9f2", "s": "#e6dcd1", "p": "#ffb5c8", "e": "#352828"},
                "idle": [
                    "...wp..wp...",
                    "...wp..wp...",
                    "...ww..ww...",
                    "..wwwwwwww..",
                    "..wwwewwpw..",
                    ".swwwwwwww..",
                    "..wwwwwww...",
                    "..ss...ss...",
                ],
                "walk": [
                    "...wp..wp...",
                    "...ww..ww...",
                    "..wwwwwwww..",
                    "..wwwewwpw..",
                    ".swwwwwwww..",
                    "..wwwwwww...",
                    "...ww..ww...",
                    "..ss....ss..",
                ],
                "sleep": [
                    "............",
                    "...wpwwp....",
                    "..wwwwwwww..",
                    "..wwwswwpw..",
                    ".swwwwwwww..",
                    "..sssssss...",
                ],
            },
            "duck": {
                "pal": {"w": "#ffffff", "s": "#dbe7f2", "e": "#27272e", "k": "#ffa938"},
                "idle": [
                    ".....www....",
                    "....wwwww...",
                    "....wwwewkk.",
                    "....wwwwkk..",
                    ".ww.wwwww...",
                    ".wwwwssww...",
                    "..wwwwwww...",
                    "....k..k....",
                ],
                "walk": [
                    ".....www....",
                    "....wwwww...",
                    "....wwwewkk.",
                    "....wwwwkk..",
                    ".ww.wwwww...",
                    ".wwwwssww...",
                    "..wwwwwww...",
                    "...k....k...",
                ],
                "sleep": [
                    "............",
                    "....wwww....",
                    "....wwswwkk.",
                    ".wwwwwwww...",
                    ".wwwwssww...",
                    "..sssssss...",
                ],
            },
            "sheep": {
                "pal": {"w": "#fcfaf5", "s": "#ddd6cc", "f": "#4a3f3b", "e": "#ffffff", "p": "#f7b2c4"},
                "idle": [
                    "..wwwwwww...",
                    ".wwwwwwwww..",
                    ".wwwwwwffww.",
                    ".wwwwffefpw.",
                    ".wwwwffffw..",
                    "..wsssssw...",
                    "...f...f....",
                    "...f...f....",
                ],
                "walk": [
                    "..wwwwwww...",
                    ".wwwwwwwww..",
                    ".wwwwwwffww.",
                    ".wwwwffefpw.",
                    ".wwwwffffw..",
                    "..wsssssw...",
                    "..f.....f...",
                    "..f.....f...",
                ],
                "sleep": [
                    "............",
                    "..wwwwwww...",
                    ".wwwwwwwww..",
                    ".wwwwffsfpw.",
                    ".wwwwffffw..",
                    "..sssssss...",
                ],
            },
            "cat": {
                "pal": {"w": "#fff5e8", "o": "#f29d4b", "b": "#694734", "e": "#2d211b", "p": "#ff9eb5"},
                "idle": [
                    "..o......o..",
                    "..oo....oo..",
                    "..oowwwbbo..",
                    "..wwwewwpw..",
                    ".o.wwwwww...",
                    ".o.wwooww...",
                    "..wwwwwww...",
                    "...w...w....",
                ],
                "walk": [
                    "..o......o..",
                    "..oo....oo..",
                    "..oowwwbbo..",
                    "..wwwewwpw..",
                    "o..wwwwww...",
                    ".o.wwooww...",
                    "..wwwwwww...",
                    "..w.....w...",
                ],
                "sleep": [
                    "............",
                    "..o....o....",
                    "..oowwwbbo..",
                    "..wwwbwwpw..",
                    ".oowwwwww...",
                    "..wwwwwww...",
                ],
            },
            "fox": {
                "pal": {"o": "#eb6f34", "h": "#ff9e5e", "w": "#fff8ef", "e": "#261c19", "d": "#572e1e"},
                "idle": [
                    "...o....o...",
                    "...oo..oo...",
                    "...oooooo...",
                    ".w.oooeoo...",
                    ".woooowww...",
                    "..ooooooo...",
                    "..ohhhhho...",
                    "...d...d....",
                ],
                "walk": [
                    "...o....o...",
                    "...oo..oo...",
                    "...oooooo...",
                    "w..oooeoo...",
                    ".woooowww...",
                    "..ooooooo...",
                    "..ohhhhho...",
                    "..d.....d...",
                ],
                "sleep": [
                    "............",
                    "..oo..oo....",
                    "..oooooo....",
                    ".wooosooo...",
                    ".woooowww...",
                    "..dddddd....",
                ],
            },
        }
        for aid, spec in specs.items():
            pal = spec["pal"]
            for state_name in ("idle", "walk", "sleep"):
                img_r = _grid_to_image(spec[state_name], pal, scale=2)
                self.bonus_animals[(aid, state_name, 1)] = img_r
                self.bonus_animals[(aid, state_name, -1)] = img_r.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
