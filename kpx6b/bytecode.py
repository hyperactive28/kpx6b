"""Encode and decode KPX6B action bytecode."""

from __future__ import annotations
from dataclasses import dataclass, field
from .constants import *


@dataclass
class Action:
    """Base action. All actions have an opcode."""
    opcode: int = 0
    raw: bytes = field(default=b"", repr=False)

    def to_bytes(self) -> bytes:
        """Serialize to bytecode. Override in subclasses."""
        return self.raw if self.raw else bytes([self.opcode])


@dataclass
class KeyClick(Action):
    """Press and release a keyboard key (opcode 0x1b, 8 bytes)."""
    keycode: int = 0
    press_delay: int = 20      # ms
    release_delay: int = 20    # ms
    repeat: int = 1

    def __post_init__(self):
        self.opcode = OP_KEY_CLICK

    def to_bytes(self) -> bytes:
        # Format: [opcode] [00] [press_hi] [press_lo] [rel_hi] [keycode] [repeat] [00]
        # Note: keycode is at offset +5 from opcode (verified from USB captures)
        return bytes([
            self.opcode,
            0x00,
            (self.press_delay >> 8) & 0xFF,
            self.press_delay & 0xFF,
            (self.release_delay >> 8) & 0xFF,
            self.keycode,
            self.repeat,
            0x00,
        ])


@dataclass
class MouseClick(Action):
    """Click a mouse button (opcode 0x1c, 8 bytes, same format as KeyClick)."""
    button: int = MOUSE_LEFT
    press_delay: int = 20
    release_delay: int = 20
    repeat: int = 1

    def __post_init__(self):
        self.opcode = OP_MOUSE_CLICK

    def to_bytes(self) -> bytes:
        return bytes([
            self.opcode,
            0x00,
            (self.press_delay >> 8) & 0xFF,
            self.press_delay & 0xFF,
            (self.release_delay >> 8) & 0xFF,
            self.button,
            self.repeat,
            0x00,
        ])


@dataclass
class LayerSwitch(Action):
    """Switch to a layer (opcode 0x0c, 2 bytes)."""
    layer: int = 0

    def __post_init__(self):
        self.opcode = OP_LAYER_SWITCH

    def to_bytes(self) -> bytes:
        return bytes([self.opcode, self.layer])


@dataclass
class Empty(Action):
    """Empty/no-op slot (opcode 0x09, 5 bytes)."""

    def __post_init__(self):
        self.opcode = OP_SAVE_MOUSE

    def to_bytes(self) -> bytes:
        return bytes([0x09, 0x00, 0x00, 0x00, 0x01])


@dataclass
class Delay(Action):
    """Wait N milliseconds (opcode 0x2e)."""
    ms: int = 20

    def __post_init__(self):
        self.opcode = OP_DELAY

    def to_bytes(self) -> bytes:
        return bytes([self.opcode, (self.ms >> 8) & 0xFF, self.ms & 0xFF])


@dataclass
class KeyDown(Action):
    """Hold a key down (opcode 0x15, 3 bytes)."""
    keycode: int = 0
    mode: int = 1  # 0=keyboard, 1=consumer

    def __post_init__(self):
        self.opcode = OP_KEY_DOWN

    def to_bytes(self) -> bytes:
        return bytes([self.opcode, 0x01 if self.mode == 0 else 0x02, self.keycode])


@dataclass
class KeyUp(Action):
    """Release a held key (opcode 0x01)."""
    keycode: int = 0

    def __post_init__(self):
        self.opcode = OP_KEY_UP

    def to_bytes(self) -> bytes:
        return bytes([self.opcode, self.keycode])


@dataclass
class ComboKey(Action):
    """Modifier combo like Ctrl+C (opcode 0x14, 7 bytes)."""
    ctrl: bool = False
    shift: bool = False
    alt: bool = False
    key1: int = 0
    key2: int = 0
    delay: int = 20
    repeat: int = 1

    def __post_init__(self):
        self.opcode = OP_COMBO_KEY

    def to_bytes(self) -> bytes:
        mod_bits = 0
        if self.ctrl:
            mod_bits |= 0x01
        if self.alt:
            mod_bits |= 0x02
        if self.shift:
            mod_bits |= 0x04
        return bytes([
            self.opcode,
            mod_bits,
            self.key1,
            self.key2,
            (self.delay >> 8) & 0xFF,
            self.delay & 0xFF,
            self.repeat,
        ])


@dataclass
class MediaDown(Action):
    """Hold a media key (opcode 0x16, 3 bytes)."""
    media_key: int = 0

    def __post_init__(self):
        self.opcode = OP_MEDIA_DOWN

    def to_bytes(self) -> bytes:
        return bytes([self.opcode, (self.media_key >> 8) & 0xFF, self.media_key & 0xFF])


@dataclass
class MediaUp(Action):
    """Release a media key (opcode 0x17, 3 bytes)."""
    media_key: int = 0

    def __post_init__(self):
        self.opcode = OP_MEDIA_UP

    def to_bytes(self) -> bytes:
        return bytes([self.opcode, (self.media_key >> 8) & 0xFF, self.media_key & 0xFF])


@dataclass
class FnLayer(Action):
    """Fn key layer switch (opcode 0x25, 3 bytes)."""
    layer: int = 0

    def __post_init__(self):
        self.opcode = OP_FN_LAYER

    def to_bytes(self) -> bytes:
        return bytes([self.opcode, 0x00, self.layer])


@dataclass
class RGBColor(Action):
    """Set per-key RGB color (opcode 0x19, 6 bytes)."""
    param1: int = 0
    param2: int = 0

    def __post_init__(self):
        self.opcode = OP_RGB_COLOR

    def to_bytes(self) -> bytes:
        return bytes([self.opcode, self.param1, 0x00, 0x00, 0x00, self.param2])


@dataclass
class RGBEffect(Action):
    """Set RGB animation effect (opcode 0x1a, 4 bytes)."""
    effect: int = 0
    speed: int = 0
    brightness: int = 0

    def __post_init__(self):
        self.opcode = OP_RGB_EFFECT

    def to_bytes(self) -> bytes:
        return bytes([self.opcode, self.effect, self.speed, self.brightness])


# Instruction sizes for decoding (bytes consumed including opcode)
OPCODE_SIZES = {
    OP_KEY_UP: 2,
    OP_KEY_TOGGLE: 2,
    OP_MOUSE_CLICK_FULL: 7,
    OP_TEXT_INPUT: None,        # variable length
    OP_WIN_R_PATH: None,        # variable length
    OP_MOUSE_SCROLL: 3,
    OP_MIDI: 3,
    OP_EXIT_CYCLE: 3,
    OP_SAVE_MOUSE: 3,
    OP_PS_ZOOM: 7,
    OP_THREAD_LOCK: 5,
    OP_LAYER_SWITCH: 2,
    OP_MOUSE_KEY_UP: 2,
    OP_MOUSE_KEY_CLICK: 2,
    OP_KEY_CLICK_MEDIA: 7,
    OP_COMBO_KEY: 7,
    OP_KEY_DOWN: 3,
    OP_MEDIA_DOWN: 3,
    OP_MEDIA_UP: 3,
    OP_RGB_COLOR: 6,
    OP_RGB_EFFECT: 4,
    OP_KEY_CLICK: 8,
    OP_MOUSE_CLICK: 8,
    OP_ACCOUNT_PATH: None,      # variable length
    OP_SURFACE_DIAL: 2,
    OP_MOUSE_MOVE: 5,
    OP_MOUSE_POS_ABS: 5,
    OP_MOUSE_MOVE_ALT: 5,
    OP_MIDI_CONTROL: 3,
    OP_ACCOUNT_LOGIN: 3,
    OP_FN_LAYER: 3,
    OP_MIDI_ENCODER: 7,
    OP_MEDIA_CLICK: 8,
    OP_DELAY: 3,
}


def decode_action(data: bytes, offset: int = 0) -> tuple[Action, int]:
    """Decode one action from bytecode at the given offset.

    Returns:
        (action, bytes_consumed)
    """
    if offset >= len(data):
        return Empty(), 0

    opcode = data[offset]
    size = OPCODE_SIZES.get(opcode)

    if opcode == OP_KEY_CLICK and offset + 8 <= len(data):
        raw = data[offset:offset + 8]
        return KeyClick(
            keycode=data[offset + 6],
            press_delay=(data[offset + 2] << 8) | data[offset + 3],
            release_delay=(data[offset + 4] << 8) | data[offset + 5],
            repeat=data[offset + 7],
        ), 8

    if opcode == OP_MOUSE_CLICK and offset + 8 <= len(data):
        return MouseClick(
            button=data[offset + 6],
            press_delay=(data[offset + 2] << 8) | data[offset + 3],
            release_delay=(data[offset + 4] << 8) | data[offset + 5],
            repeat=data[offset + 7],
        ), 8

    if opcode == OP_LAYER_SWITCH and offset + 2 <= len(data):
        return LayerSwitch(layer=data[offset + 1]), 2

    if opcode == OP_COMBO_KEY and offset + 7 <= len(data):
        mod = data[offset + 1]
        return ComboKey(
            ctrl=bool(mod & 0x01),
            alt=bool(mod & 0x02),
            shift=bool(mod & 0x04),
            key1=data[offset + 2],
            key2=data[offset + 3],
            delay=(data[offset + 4] << 8) | data[offset + 5],
            repeat=data[offset + 6],
        ), 7

    if opcode == OP_KEY_DOWN and offset + 3 <= len(data):
        return KeyDown(
            mode=0 if data[offset + 1] == 0x01 else 1,
            keycode=data[offset + 2],
        ), 3

    if opcode == OP_KEY_UP and offset + 2 <= len(data):
        return KeyUp(keycode=data[offset + 1]), 2

    if opcode == OP_MEDIA_DOWN and offset + 3 <= len(data):
        return MediaDown(media_key=(data[offset + 1] << 8) | data[offset + 2]), 3

    if opcode == OP_MEDIA_UP and offset + 3 <= len(data):
        return MediaUp(media_key=(data[offset + 1] << 8) | data[offset + 2]), 3

    if opcode == OP_FN_LAYER and offset + 3 <= len(data):
        return FnLayer(layer=data[offset + 2]), 3

    if opcode == OP_RGB_EFFECT and offset + 4 <= len(data):
        return RGBEffect(
            effect=data[offset + 1],
            speed=data[offset + 2],
            brightness=data[offset + 3],
        ), 4

    if opcode == OP_DELAY and offset + 3 <= len(data):
        return Delay(ms=(data[offset + 1] << 8) | data[offset + 2]), 3

    # For known-size opcodes we don't have a specific class for, return generic
    if size is not None and offset + size <= len(data):
        raw = data[offset:offset + size]
        return Action(opcode=opcode, raw=raw), size

    # Variable-length or unknown: scan for next 00 01 terminator
    end = offset + 1
    while end < len(data) - 1:
        if data[end] == 0x00 and data[end + 1] == 0x01:
            end += 2
            break
        end += 1
    else:
        end = len(data)

    raw = data[offset:end]
    return Action(opcode=opcode, raw=raw), end - offset


def decode_action_list(data: bytes) -> list[Action]:
    """Decode all actions from a bytecode blob."""
    actions = []
    offset = 0
    while offset < len(data):
        # Skip separator bytes (0x00 0x01 between instructions)
        if data[offset] == 0x00 and offset + 1 < len(data) and data[offset + 1] == 0x01:
            offset += 2
            continue
        if data[offset] == 0x01 and offset + 1 < len(data) and data[offset + 1] in OPCODE_SIZES:
            offset += 1  # skip single 0x01 prefix (execution mode = single)
            continue
        if data[offset] == 0xFF and offset + 1 < len(data) and data[offset + 1] in OPCODE_SIZES:
            offset += 1  # skip 0xFF prefix (execution mode = loop)
            continue
        if data[offset] == 0x00:
            offset += 1
            continue

        action, consumed = decode_action(data, offset)
        if consumed == 0:
            offset += 1
            continue
        actions.append(action)
        offset += consumed

    return actions


def encode_action_list(actions: list[Action], exec_mode: int = EXEC_PREFIX_SINGLE) -> bytes:
    """Encode a list of actions into bytecode with separators.

    Args:
        actions: List of Action objects
        exec_mode: EXEC_PREFIX_SINGLE (0x01) or EXEC_PREFIX_LOOP (0xFF)

    Returns:
        Bytecode bytes with execution prefix and 00 01 separators
    """
    if not actions:
        return Empty().to_bytes()

    parts = []
    for i, action in enumerate(actions):
        prefix = exec_mode if i == 0 else 0x01
        parts.append(bytes([prefix]) + action.to_bytes())

    # Join with 00 01 separator
    result = bytearray()
    for i, part in enumerate(parts):
        result.extend(part)
        if i < len(parts) - 1:
            result.extend(b"\x00\x01")

    return bytes(result)
