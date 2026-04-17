"""HID keycode and media key lookup tables."""

# Standard HID keyboard usage codes
KEYCODE_MAP = {
    "A": 0x04, "B": 0x05, "C": 0x06, "D": 0x07,
    "E": 0x08, "F": 0x09, "G": 0x0A, "H": 0x0B,
    "I": 0x0C, "J": 0x0D, "K": 0x0E, "L": 0x0F,
    "M": 0x10, "N": 0x11, "O": 0x12, "P": 0x13,
    "Q": 0x14, "R": 0x15, "S": 0x16, "T": 0x17,
    "U": 0x18, "V": 0x19, "W": 0x1A, "X": 0x1B,
    "Y": 0x1C, "Z": 0x1D,
    "1": 0x1E, "2": 0x1F, "3": 0x20, "4": 0x21,
    "5": 0x22, "6": 0x23, "7": 0x24, "8": 0x25,
    "9": 0x26, "0": 0x27,
    "ENTER": 0x28, "ESC": 0x29, "BACKSPACE": 0x2A,
    "TAB": 0x2B, "SPACE": 0x2C,
    "MINUS": 0x2D, "EQUAL": 0x2E,
    "LEFT_BRACKET": 0x2F, "RIGHT_BRACKET": 0x30,
    "BACKSLASH": 0x31, "SEMICOLON": 0x33, "QUOTE": 0x34,
    "GRAVE": 0x35, "COMMA": 0x36, "PERIOD": 0x37, "SLASH": 0x38,
    "CAPS_LOCK": 0x39,
    "F1": 0x3A, "F2": 0x3B, "F3": 0x3C, "F4": 0x3D,
    "F5": 0x3E, "F6": 0x3F, "F7": 0x40, "F8": 0x41,
    "F9": 0x42, "F10": 0x43, "F11": 0x44, "F12": 0x45,
    "F13": 0x68, "F14": 0x69, "F15": 0x6A, "F16": 0x6B,
    "F17": 0x6C, "F18": 0x6D, "F19": 0x6E, "F20": 0x6F,
    "F21": 0x70, "F22": 0x71, "F23": 0x72, "F24": 0x73,
    "PRINT_SCREEN": 0x46, "SCROLL_LOCK": 0x47, "PAUSE": 0x48,
    "INSERT": 0x49, "HOME": 0x4A, "PAGE_UP": 0x4B,
    "DELETE": 0x4C, "END": 0x4D, "PAGE_DOWN": 0x4E,
    "RIGHT": 0x4F, "LEFT": 0x50, "DOWN": 0x51, "UP": 0x52,
    "NUM_LOCK": 0x53,
    "KP_SLASH": 0x54, "KP_STAR": 0x55, "KP_MINUS": 0x56,
    "KP_PLUS": 0x57, "KP_ENTER": 0x58,
    "KP_1": 0x59, "KP_2": 0x5A, "KP_3": 0x5B,
    "KP_4": 0x5C, "KP_5": 0x5D, "KP_6": 0x5E,
    "KP_7": 0x5F, "KP_8": 0x60, "KP_9": 0x61,
    "KP_0": 0x62, "KP_PERIOD": 0x63,
}

# Modifier keys
MODIFIER_MAP = {
    "LCTRL": 0x01, "LSHIFT": 0x02, "LALT": 0x04, "LWIN": 0x08,
    "RCTRL": 0x10, "RSHIFT": 0x20, "RALT": 0x40, "RWIN": 0x80,
    "CTRL": 0x01, "SHIFT": 0x02, "ALT": 0x04, "WIN": 0x08,
}

# Consumer/media key usage codes
MEDIA_KEY_MAP = {
    "VOLUME_UP": 0xE9,
    "VOLUME_DOWN": 0xEA,
    "MUTE": 0xE2,
    "PLAY_PAUSE": 0xCD,
    "STOP": 0xB7,
    "NEXT_TRACK": 0xB5,
    "PREV_TRACK": 0xB6,
    "BRIGHTNESS_UP": 0x6F,
    "BRIGHTNESS_DOWN": 0x70,
}

# Reverse lookup: code -> name
KEYCODE_NAMES = {v: k for k, v in KEYCODE_MAP.items()}
MEDIA_KEY_NAMES = {v: k for k, v in MEDIA_KEY_MAP.items()}


def keycode_from_name(name: str) -> int:
    """Look up HID keycode by name. Case-insensitive."""
    upper = name.upper().replace(" ", "_")
    if upper in KEYCODE_MAP:
        return KEYCODE_MAP[upper]
    if upper in MEDIA_KEY_MAP:
        return MEDIA_KEY_MAP[upper]
    raise ValueError(f"Unknown key name: {name}")


def name_from_keycode(code: int) -> str:
    """Return human-readable name for a keycode."""
    if code in KEYCODE_NAMES:
        return KEYCODE_NAMES[code]
    if code in MEDIA_KEY_NAMES:
        return MEDIA_KEY_NAMES[code]
    return f"0x{code:02X}"
