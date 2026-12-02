"""Compact 60% keyboard grid layout and Windows virtual-key mapping."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class KeySlot:
    key_id: str
    label: str
    row: int
    x_units: float
    width_units: float


# 5-row compact 60% + arrows layout, exactly 15.0 units wide per row.
_ROW_SPECS: list[list[tuple[str, str, float]]] = [
    [
        ("GRAVE", "`~", 1.0),
        ("1", "1", 1.0),
        ("2", "2", 1.0),
        ("3", "3", 1.0),
        ("4", "4", 1.0),
        ("5", "5", 1.0),
        ("6", "6", 1.0),
        ("7", "7", 1.0),
        ("8", "8", 1.0),
        ("9", "9", 1.0),
        ("0", "0", 1.0),
        ("MINUS", "-_", 1.0),
        ("EQUAL", "=+", 1.0),
        ("BKSP", "Bksp", 2.0),
    ],
    [
        ("TAB", "Tab", 1.5),
        ("Q", "Q", 1.0),
        ("W", "W", 1.0),
        ("E", "E", 1.0),
        ("R", "R", 1.0),
        ("T", "T", 1.0),
        ("Y", "Y", 1.0),
        ("U", "U", 1.0),
        ("I", "I", 1.0),
        ("O", "O", 1.0),
        ("P", "P", 1.0),
        ("LBRACKET", "[{", 1.0),
        ("RBRACKET", "]}", 1.0),
        ("BSLASH", "\\|", 1.5),
    ],
    [
        ("CAPS", "Caps", 1.75),
        ("A", "A", 1.0),
        ("S", "S", 1.0),
        ("D", "D", 1.0),
        ("F", "F", 1.0),
        ("G", "G", 1.0),
        ("H", "H", 1.0),
        ("J", "J", 1.0),
        ("K", "K", 1.0),
        ("L", "L", 1.0),
        ("SEMICOLON", ";:", 1.0),
        ("QUOTE", "'\"", 1.0),
        ("ENTER", "Enter", 2.25),
    ],
    [
        ("LSHIFT", "Shift", 2.25),
        ("Z", "Z", 1.0),
        ("X", "X", 1.0),
        ("C", "C", 1.0),
        ("V", "V", 1.0),
        ("B", "B", 1.0),
        ("N", "N", 1.0),
        ("M", "M", 1.0),
        ("COMMA", ",<", 1.0),
        ("PERIOD", ".>", 1.0),
        ("SLASH", "/?", 1.0),
        ("RSHIFT", "Shift", 2.75),
    ],
    [
        ("LCTRL", "Ctrl", 1.25),
        ("LWIN", "Win", 1.25),
        ("LALT", "Alt", 1.25),
        ("SPACE", "Space", 5.25),
        ("RALT", "Alt", 1.0),
        ("RCTRL", "Ctrl", 1.0),
        ("LEFT", "<", 1.0),
        ("UP", "^", 1.0),
        ("DOWN", "v", 1.0),
        ("RIGHT", ">", 1.0),
    ],
]


def build_key_slots() -> list[KeySlot]:
    slots: list[KeySlot] = []
    for row_idx, row_items in enumerate(_ROW_SPECS):
        x = 0.0
        for key_id, label, width in row_items:
            slots.append(KeySlot(key_id=key_id, label=label, row=row_idx, x_units=x, width_units=width))
            x += width
    return slots


KEY_SLOTS: list[KeySlot] = build_key_slots()
KEY_SLOT_MAP: dict[str, KeySlot] = {s.key_id: s for s in KEY_SLOTS}


# Windows Virtual-Key (vkCode) -> canonical key_id
VK_TO_KEY_ID: dict[int, str] = {
    0x08: "BKSP",
    0x09: "TAB",
    0x0D: "ENTER",
    0x14: "CAPS",
    0x1B: "GRAVE",  # Esc shares the top-left corner key on 60% layout
    0x20: "SPACE",
    0x25: "LEFT",
    0x26: "UP",
    0x27: "RIGHT",
    0x28: "DOWN",
    0x2E: "BKSP",   # Delete shares backspace key on 60% layout
    0x5B: "LWIN",
    0x5C: "LWIN",
    0x5D: "RALT",
    0xA0: "LSHIFT",
    0xA1: "RSHIFT",
    0x10: "LSHIFT",
    0xA2: "LCTRL",
    0xA3: "RCTRL",
    0x11: "LCTRL",
    0xA4: "LALT",
    0xA5: "RALT",
    0x12: "LALT",
    0xBA: "SEMICOLON",
    0xBB: "EQUAL",
    0xBC: "COMMA",
    0xBD: "MINUS",
    0xBE: "PERIOD",
    0xBF: "SLASH",
    0xC0: "GRAVE",
    0xDB: "LBRACKET",
    0xDC: "BSLASH",
    0xDD: "RBRACKET",
    0xDE: "QUOTE",
}

for _digit in range(ord("0"), ord("9") + 1):
    VK_TO_KEY_ID[_digit] = chr(_digit)

for _letter in range(ord("A"), ord("Z") + 1):
    VK_TO_KEY_ID[_letter] = chr(_letter)

# Numpad digits map onto number keys if used
for _offset in range(10):
    VK_TO_KEY_ID[0x60 + _offset] = str(_offset)


def vk_to_key_id(vk_code: int) -> str:
    """Resolve a Windows virtual-key code into a canonical key ID."""
    if vk_code in VK_TO_KEY_ID:
        return VK_TO_KEY_ID[vk_code]
    if 0x70 <= vk_code <= 0x87:
        return f"F{vk_code - 0x6F}"
    return f"KEY_{vk_code:02X}"
