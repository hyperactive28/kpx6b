"""Configuration read/write API routes."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from kpx6b.keycodes import keycode_from_name, name_from_keycode, KEYCODE_MAP, MEDIA_KEY_MAP
from kpx6b.constants import (
    MOUSE_LEFT, MOUSE_MIDDLE, MOUSE_RIGHT,
    OP_KEY_CLICK, OP_MOUSE_CLICK, OP_COMBO_KEY, OP_KEY_DOWN, OP_KEY_UP,
    OP_MEDIA_DOWN, OP_MEDIA_UP, OP_LAYER_SWITCH, OP_DELAY,
    OP_MOUSE_KEY_CLICK, OP_EXIT_CYCLE,
    EXEC_PREFIX_SINGLE, EXEC_PREFIX_LOOP,
    OPCODE_NAMES,
)

router = APIRouter()


class KeyAssignment(BaseModel):
    key_name: str
    press_delay: int = 20
    release_delay: int = 20
    repeat: int = 1


class MouseAssignment(BaseModel):
    button: str = "left"  # left, middle, right
    press_delay: int = 20
    release_delay: int = 20
    repeat: int = 1


class ExecModeUpdate(BaseModel):
    loop: bool = False


class ComboAssignment(BaseModel):
    ctrl: bool = False
    shift: bool = False
    alt: bool = False
    key_name: str = "C"
    delay: int = 20


class DelayAssignment(BaseModel):
    ms: int = 100


class LayerSwitchAssignment(BaseModel):
    layer: int = 0


# ── Config scanning ──

def _find_all_instructions(config: bytearray) -> list[dict]:
    """Find KeyClick and MouseClick instructions using the proven byte pattern.

    Only matches the specific 8-byte pattern we've verified from USB captures:
    [exec_prefix] [0x1b|0x1c] [00] [delay_hi] [00] [delay_lo] [keycode] [repeat] [00]

    The exec_prefix (0x01=single, 0xff=loop) is at offset-1 from the opcode.
    The keycode/button is always at opcode+5.
    """
    results = []
    # Only scan the bytecode section (starts after offset 860)
    i = 860
    while i < len(config) - 8:
        opcode = config[i]

        # Match KeyClick (0x1b) or MouseClick (0x1c) with the exact pattern:
        # [opcode] [00] [XX] [00|XX] [XX] [keycode] [repeat] [00]
        # The key indicator is: byte+1 == 0x00 and the instruction is 8 bytes
        if opcode in (OP_KEY_CLICK, OP_MOUSE_CLICK) and config[i + 1] == 0x00:
            # Verify this looks like a real instruction by checking structure
            keycode = config[i + 5]
            repeat = config[i + 6]

            # Sanity: keycode should be in a reasonable range, repeat 0-255
            if keycode > 0 and repeat <= 10:
                exec_prefix = config[i - 1] if i > 0 else EXEC_PREFIX_SINGLE

                if opcode == OP_KEY_CLICK:
                    results.append({
                        "index": len(results),
                        "offset": i,
                        "type": "key",
                        "opcode": opcode,
                        "opcode_name": "Key Click",
                        "keycode": keycode,
                        "name": name_from_keycode(keycode),
                        "loop": exec_prefix == EXEC_PREFIX_LOOP,
                    })
                else:
                    button = keycode
                    bname = {MOUSE_LEFT: "Mouse Left", MOUSE_MIDDLE: "Mouse Middle",
                             MOUSE_RIGHT: "Mouse Right"}.get(button, f"Mouse 0x{button:02x}")
                    results.append({
                        "index": len(results),
                        "offset": i,
                        "type": "mouse",
                        "opcode": opcode,
                        "opcode_name": "Mouse Click",
                        "keycode": button,
                        "name": bname,
                        "loop": exec_prefix == EXEC_PREFIX_LOOP,
                        "button": {MOUSE_LEFT: "left", MOUSE_MIDDLE: "middle",
                                   MOUSE_RIGHT: "right"}.get(button, "left"),
                    })
                i += 8  # skip the full instruction
                continue

        i += 1

    return results


def _combo_name(mod_bits, key1):
    parts = []
    if mod_bits & 0x01: parts.append("Ctrl")
    if mod_bits & 0x04: parts.append("Shift")
    if mod_bits & 0x02: parts.append("Alt")
    parts.append(name_from_keycode(key1))
    return "+".join(parts)


# ── Routes ──

@router.get("/keys")
async def get_keys():
    """Get all key/action assignments."""
    import web.main as wm
    if not wm.current_config:
        raise HTTPException(status_code=400, detail="No config loaded. Click 'Connect' first.")
    return {"keys": _find_all_instructions(wm.current_config)}


@router.put("/key/{index}")
async def set_key(index: int, assignment: KeyAssignment):
    """Set a key to a keyboard key click."""
    import web.main as wm
    if not wm.current_config:
        raise HTTPException(status_code=400, detail="No config loaded")

    try:
        keycode = keycode_from_name(assignment.key_name)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unknown key: {assignment.key_name}")

    instrs = _find_all_instructions(wm.current_config)
    if index >= len(instrs):
        raise HTTPException(status_code=404, detail=f"Key index {index} not found")

    offset = instrs[index]["offset"]
    _write_keyclick(wm.current_config, offset, keycode,
                    assignment.press_delay, assignment.repeat)

    return {"status": "updated", "index": index, "key": assignment.key_name}


@router.put("/key/{index}/mouse")
async def set_mouse(index: int, assignment: MouseAssignment):
    """Set a key to a mouse click."""
    import web.main as wm
    if not wm.current_config:
        raise HTTPException(status_code=400, detail="No config loaded")

    button_map = {"left": MOUSE_LEFT, "middle": MOUSE_MIDDLE, "right": MOUSE_RIGHT}
    button = button_map.get(assignment.button, MOUSE_LEFT)

    instrs = _find_all_instructions(wm.current_config)
    if index >= len(instrs):
        raise HTTPException(status_code=404, detail=f"Key index {index} not found")

    offset = instrs[index]["offset"]
    _write_mouseclick(wm.current_config, offset, button,
                      assignment.press_delay, assignment.repeat)

    return {"status": "updated", "index": index, "button": assignment.button}


@router.put("/key/{index}/combo")
async def set_combo(index: int, assignment: ComboAssignment):
    """Set a key to a combo key (e.g., Ctrl+C)."""
    import web.main as wm
    if not wm.current_config:
        raise HTTPException(status_code=400, detail="No config loaded")

    try:
        keycode = keycode_from_name(assignment.key_name)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unknown key: {assignment.key_name}")

    instrs = _find_all_instructions(wm.current_config)
    if index >= len(instrs):
        raise HTTPException(status_code=404, detail=f"Key index {index} not found")

    offset = instrs[index]["offset"]
    mod_bits = 0
    if assignment.ctrl: mod_bits |= 0x01
    if assignment.alt: mod_bits |= 0x02
    if assignment.shift: mod_bits |= 0x04

    # Combo key is 7 bytes: [0x14] [mod_bits] [key1] [key2] [delay_hi] [delay_lo] [repeat]
    # We need to fit this into the existing 8-byte slot
    if offset > 0:
        wm.current_config[offset - 1] = EXEC_PREFIX_SINGLE
    wm.current_config[offset] = OP_COMBO_KEY
    wm.current_config[offset + 1] = mod_bits
    wm.current_config[offset + 2] = keycode
    wm.current_config[offset + 3] = 0x00  # key2
    wm.current_config[offset + 4] = (assignment.delay >> 8) & 0xFF
    wm.current_config[offset + 5] = assignment.delay & 0xFF
    wm.current_config[offset + 6] = 0x01  # repeat
    wm.current_config[offset + 7] = 0x00

    name = _combo_name(mod_bits, keycode)
    return {"status": "updated", "index": index, "combo": name}


@router.put("/key/{index}/exec")
async def set_exec_mode(index: int, update: ExecModeUpdate):
    """Set execution mode (single vs loop) for a key."""
    import web.main as wm
    if not wm.current_config:
        raise HTTPException(status_code=400, detail="No config loaded")

    instrs = _find_all_instructions(wm.current_config)
    if index >= len(instrs):
        raise HTTPException(status_code=404, detail=f"Key index {index} not found")

    offset = instrs[index]["offset"]
    if offset > 0:
        wm.current_config[offset - 1] = EXEC_PREFIX_LOOP if update.loop else EXEC_PREFIX_SINGLE

    return {"status": "updated", "index": index, "loop": update.loop}


@router.get("/keycodes")
async def list_keycodes():
    """List all available key names."""
    return {
        "keyboard": sorted(KEYCODE_MAP.keys()),
        "media": sorted(MEDIA_KEY_MAP.keys()),
        "mouse": ["left", "middle", "right"],
    }


# ── Bytecode writers ──

def _write_keyclick(config, offset, keycode, press_delay=20, repeat=1):
    if offset > 0:
        config[offset - 1] = EXEC_PREFIX_SINGLE
    config[offset] = OP_KEY_CLICK
    config[offset + 1] = 0x00
    config[offset + 2] = (press_delay >> 8) & 0xFF
    config[offset + 3] = press_delay & 0xFF
    config[offset + 4] = 0x14  # release delay hi (always 20)
    config[offset + 5] = keycode
    config[offset + 6] = repeat
    config[offset + 7] = 0x00


def _write_mouseclick(config, offset, button, press_delay=20, repeat=1):
    if offset > 0:
        config[offset - 1] = EXEC_PREFIX_SINGLE
    config[offset] = OP_MOUSE_CLICK
    config[offset + 1] = 0x00
    config[offset + 2] = (press_delay >> 8) & 0xFF
    config[offset + 3] = press_delay & 0xFF
    config[offset + 4] = 0x14
    config[offset + 5] = button
    config[offset + 6] = repeat
    config[offset + 7] = 0x00
