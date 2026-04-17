"""Configuration read/write API routes."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from kpx6b.keycodes import keycode_from_name, name_from_keycode, KEYCODE_MAP, MEDIA_KEY_MAP
from kpx6b.constants import MOUSE_LEFT, MOUSE_MIDDLE, MOUSE_RIGHT

router = APIRouter()


class KeyAssignment(BaseModel):
    key_name: str
    press_delay: int = 20
    release_delay: int = 20
    repeat: int = 1


def _find_keyclicks(config: bytearray) -> list[dict]:
    """Find all KeyClick/MouseClick instructions in config."""
    results = []
    for i in range(len(config) - 7):
        if config[i] in (0x1B, 0x1C):
            if ((i + 5 < len(config)) and
                (config[i + 3] == 0x14 or config[i + 4] == 0x14 or config[i + 2] == 0x14)):
                opcode = config[i]
                keycode = config[i + 5]
                exec_prefix = config[i - 1] if i > 0 else 0x01

                if opcode == 0x1B:
                    name = name_from_keycode(keycode)
                    action_type = "key"
                else:
                    name = {MOUSE_LEFT: "Mouse Left", MOUSE_MIDDLE: "Mouse Middle",
                            MOUSE_RIGHT: "Mouse Right"}.get(keycode, f"Mouse 0x{keycode:02x}")
                    action_type = "mouse"

                results.append({
                    "index": len(results),
                    "offset": i,
                    "type": action_type,
                    "opcode": opcode,
                    "keycode": keycode,
                    "name": name,
                    "loop": exec_prefix == 0xFF,
                })
    return results


@router.get("/keys")
async def get_keys():
    """Get all key assignments."""
    import web.main as wm
    if not wm.current_config:
        raise HTTPException(status_code=400, detail="No config loaded")
    return {"keys": _find_keyclicks(wm.current_config)}


@router.put("/key/{index}")
async def set_key(index: int, assignment: KeyAssignment):
    """Set a key's assignment."""
    import web.main as wm
    if not wm.current_config:
        raise HTTPException(status_code=400, detail="No config loaded")

    try:
        keycode = keycode_from_name(assignment.key_name)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unknown key: {assignment.key_name}")

    keyclicks = _find_keyclicks(wm.current_config)
    if index >= len(keyclicks):
        raise HTTPException(status_code=404, detail=f"Key index {index} not found")

    offset = keyclicks[index]["offset"]

    # Write full KeyClick instruction
    if offset > 0:
        wm.current_config[offset - 1] = 0x01  # single execution
    wm.current_config[offset] = 0x1B          # KeyClick opcode
    wm.current_config[offset + 1] = 0x00
    wm.current_config[offset + 2] = (assignment.press_delay >> 8) & 0xFF
    wm.current_config[offset + 3] = assignment.press_delay & 0xFF
    wm.current_config[offset + 4] = (assignment.release_delay >> 8) & 0xFF
    wm.current_config[offset + 5] = keycode
    wm.current_config[offset + 6] = assignment.repeat
    wm.current_config[offset + 7] = 0x00

    return {"status": "updated", "index": index, "key": assignment.key_name, "keycode": keycode}


@router.get("/keycodes")
async def list_keycodes():
    """List all available key names."""
    return {
        "keyboard": sorted(KEYCODE_MAP.keys()),
        "media": sorted(MEDIA_KEY_MAP.keys()),
    }
