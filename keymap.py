"""Linux evdev キーコードから Windows 仮想キーコード (VK_*) への変換表。"""

from typing import Dict, Tuple

# 値形式: { Linux evdevキーコード: (Windows仮想キーコード, 拡張キーフラグ) }
# Linux側のキーコード値は linux/input-event-codes.h に準拠する。
EVDEV_TO_WIN: Dict[int, Tuple[int, bool]] = {
    # 制御キー・ファンクションキー
    1: (0x1B, False),    # KEY_ESC -> VK_ESCAPE
    59: (0x70, False),   # KEY_F1
    60: (0x71, False),   # KEY_F2
    61: (0x72, False),   # KEY_F3
    62: (0x73, False),   # KEY_F4
    63: (0x74, False),   # KEY_F5
    64: (0x75, False),   # KEY_F6
    65: (0x76, False),   # KEY_F7
    66: (0x77, False),   # KEY_F8
    67: (0x78, False),   # KEY_F9
    68: (0x79, False),   # KEY_F10
    87: (0x7A, False),   # KEY_F11
    88: (0x7B, False),   # KEY_F12
    99: (0x2C, True),    # KEY_SYSRQ -> VK_SNAPSHOT (PrintScreen)
    70: (0x91, False),   # KEY_SCROLLLOCK -> VK_SCROLL
    119: (0x13, False),  # KEY_PAUSE -> VK_PAUSE

    # 数字キー (メイン)
    2: (0x31, False),    # KEY_1
    3: (0x32, False),    # KEY_2
    4: (0x33, False),    # KEY_3
    5: (0x34, False),    # KEY_4
    6: (0x35, False),    # KEY_5
    7: (0x36, False),    # KEY_6
    8: (0x37, False),    # KEY_7
    9: (0x38, False),    # KEY_8
    10: (0x39, False),   # KEY_9
    11: (0x30, False),   # KEY_0

    # アルファベットキー
    30: (0x41, False),   # KEY_A
    48: (0x42, False),   # KEY_B
    46: (0x43, False),   # KEY_C
    32: (0x44, False),   # KEY_D
    18: (0x45, False),   # KEY_E
    33: (0x46, False),   # KEY_F
    34: (0x47, False),   # KEY_G
    35: (0x48, False),   # KEY_H
    23: (0x49, False),   # KEY_I
    36: (0x4A, False),   # KEY_J
    37: (0x4B, False),   # KEY_K
    38: (0x4C, False),   # KEY_L
    50: (0x4D, False),   # KEY_M
    49: (0x4E, False),   # KEY_N
    24: (0x4F, False),   # KEY_O
    25: (0x50, False),   # KEY_P
    16: (0x51, False),   # KEY_Q
    19: (0x52, False),   # KEY_R
    31: (0x53, False),   # KEY_S
    20: (0x54, False),   # KEY_T
    22: (0x55, False),   # KEY_U
    47: (0x56, False),   # KEY_V
    17: (0x57, False),   # KEY_W
    45: (0x58, False),   # KEY_X
    21: (0x59, False),   # KEY_Y
    44: (0x5A, False),   # KEY_Z

    # 編集・移動・空白系
    14: (0x08, False),   # KEY_BACKSPACE -> VK_BACK
    15: (0x09, False),   # KEY_TAB -> VK_TAB
    28: (0x0D, False),   # KEY_ENTER -> VK_RETURN
    57: (0x20, False),   # KEY_SPACE -> VK_SPACE
    58: (0x14, False),   # KEY_CAPSLOCK -> VK_CAPITAL

    # 記号・OEMキー
    12: (0xBD, False),   # KEY_MINUS -> VK_OEM_MINUS
    13: (0xBB, False),   # KEY_EQUAL -> VK_OEM_PLUS
    26: (0xDB, False),   # KEY_LEFTBRACE -> VK_OEM_4
    27: (0xDD, False),   # KEY_RIGHTBRACE -> VK_OEM_6
    39: (0xBA, False),   # KEY_SEMICOLON -> VK_OEM_1
    40: (0xDE, False),   # KEY_APOSTROPHE -> VK_OEM_7
    41: (0xC0, False),   # KEY_GRAVE -> VK_OEM_3
    43: (0xDC, False),   # KEY_BACKSLASH -> VK_OEM_5
    51: (0xBC, False),   # KEY_COMMA -> VK_OEM_COMMA
    52: (0xBE, False),   # KEY_DOT -> VK_OEM_PERIOD
    53: (0xBF, False),   # KEY_SLASH -> VK_OEM_2

    # 修飾キー
    42: (0xA0, False),   # KEY_LEFTSHIFT -> VK_LSHIFT
    54: (0xA1, False),   # KEY_RIGHTSHIFT -> VK_RSHIFT
    29: (0xA2, False),   # KEY_LEFTCTRL -> VK_LCONTROL
    97: (0xA3, True),    # KEY_RIGHTCTRL -> VK_RCONTROL
    56: (0xA4, False),   # KEY_LEFTALT -> VK_LMENU
    100: (0xA5, True),   # KEY_RIGHTALT -> VK_RMENU
    125: (0x5B, True),   # KEY_LEFTMETA -> VK_LWIN
    126: (0x5C, True),   # KEY_RIGHTMETA -> VK_RWIN
    127: (0x5D, True),   # KEY_COMPOSE -> VK_APPS (メニューキー)

    # ナビゲーション・矢印キー (拡張キー)
    110: (0x2D, True),   # KEY_INSERT -> VK_INSERT
    111: (0x2E, True),   # KEY_DELETE -> VK_DELETE
    102: (0x24, True),   # KEY_HOME -> VK_HOME
    107: (0x23, True),   # KEY_END -> VK_END
    104: (0x21, True),   # KEY_PAGEUP -> VK_PRIOR
    109: (0x22, True),   # KEY_PAGEDOWN -> VK_NEXT
    103: (0x26, True),   # KEY_UP -> VK_UP
    108: (0x28, True),   # KEY_DOWN -> VK_DOWN
    105: (0x25, True),   # KEY_LEFT -> VK_LEFT
    106: (0x27, True),   # KEY_RIGHT -> VK_RIGHT

    # テンキー
    69: (0x90, True),    # KEY_NUMLOCK -> VK_NUMLOCK
    82: (0x60, False),   # KEY_KP0 -> VK_NUMPAD0
    79: (0x61, False),   # KEY_KP1 -> VK_NUMPAD1
    80: (0x62, False),   # KEY_KP2 -> VK_NUMPAD2
    81: (0x63, False),   # KEY_KP3 -> VK_NUMPAD3
    75: (0x64, False),   # KEY_KP4 -> VK_NUMPAD4
    76: (0x65, False),   # KEY_KP5 -> VK_NUMPAD5
    77: (0x66, False),   # KEY_KP6 -> VK_NUMPAD6
    71: (0x67, False),   # KEY_KP7 -> VK_NUMPAD7
    72: (0x68, False),   # KEY_KP8 -> VK_NUMPAD8
    73: (0x69, False),   # KEY_KP9 -> VK_NUMPAD9
    83: (0x6E, False),   # KEY_KPDOT -> VK_DECIMAL
    96: (0x0D, True),    # KEY_KPENTER -> VK_RETURN (拡張)
    78: (0x6B, False),   # KEY_KPPLUS -> VK_ADD
    74: (0x6D, False),   # KEY_KPMINUS -> VK_SUBTRACT
    55: (0x6A, False),   # KEY_KPASTERISK -> VK_MULTIPLY
    98: (0x6F, True),    # KEY_KPSLASH -> VK_DIVIDE

    # 日本語配列 (JIS) 固有キー
    85: (0xF3, False),   # KEY_ZENKAKUHANKAKU -> 半角/全角
    89: (0xE2, False),   # KEY_RO -> ろ (\_)
    92: (0x1C, False),   # KEY_HENKAN -> 変換
    93: (0xF2, False),   # KEY_KATAKANAHIRAGANA -> カタカナ/ひらがな
    94: (0x1D, False),   # KEY_MUHENKAN -> 無変換
    124: (0xDC, False),  # KEY_YEN -> ￥ (|)
}
