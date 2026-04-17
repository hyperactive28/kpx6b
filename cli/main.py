#!/usr/bin/env python3
"""KPX6B CLI - Command-line configuration tool."""

import argparse
import json
import sys

from kpx6b.device import KPX6BDevice, DeviceNotFoundError
from kpx6b.bytecode import KeyClick, MouseClick, decode_action_list
from kpx6b.keycodes import keycode_from_name, name_from_keycode
from kpx6b.constants import MOUSE_LEFT, MOUSE_MIDDLE, MOUSE_RIGHT


def cmd_status(args):
    """Check if device is connected."""
    try:
        path = KPX6BDevice.find_device()
        print(f"KPX6B found: {path.decode()}")
    except DeviceNotFoundError as e:
        print(f"Not found: {e}")
        return 1
    return 0


def cmd_dump(args):
    """Read config from device and display it."""
    try:
        with KPX6BDevice() as dev:
            config_data, picture_data, device_info = dev.read_config()
            print(f"Device memory: {device_info.get('memory_size', '?')} bytes")
            print(f"Config data: {len(config_data)} bytes")
            print(f"Picture data: {len(picture_data)} bytes")

            # Show hex dump of config
            if args.hex:
                for i in range(0, min(len(config_data), 200), 16):
                    chunk = config_data[i:i + 16]
                    hex_str = " ".join(f"{b:02x}" for b in chunk)
                    print(f"  {i:4d}: {hex_str}")

            # Find and display KeyClick instructions
            print("\nKey assignments found:")
            for i in range(len(config_data) - 7):
                if config_data[i] == 0x1B and i + 5 < len(config_data):
                    if config_data[i + 2] == 0x14 or config_data[i + 3] == 0x14:
                        kc = config_data[i + 6] if i + 6 < len(config_data) else 0
                        name = name_from_keycode(kc)
                        print(f"  offset {i}: KeyClick {name} (0x{kc:02x})")
                elif config_data[i] == 0x1C and i + 5 < len(config_data):
                    if config_data[i + 2] == 0x14 or config_data[i + 3] == 0x14:
                        btn = config_data[i + 6] if i + 6 < len(config_data) else 0
                        bname = {MOUSE_LEFT: "Left", MOUSE_MIDDLE: "Middle", MOUSE_RIGHT: "Right"}.get(btn, f"0x{btn:02x}")
                        print(f"  offset {i}: MouseClick {bname}")
    except DeviceNotFoundError as e:
        print(f"Error: {e}")
        return 1
    return 0


def cmd_set_key(args):
    """Set a key to a keyboard character."""
    key_index = args.index
    key_name = args.key

    try:
        keycode = keycode_from_name(key_name)
    except ValueError:
        print(f"Unknown key: {key_name}")
        print("Examples: A, B, C, 1, 2, ENTER, ESC, SPACE, F1-F24")
        return 1

    try:
        with KPX6BDevice() as dev:
            # Read current config
            config_data, picture_data, device_info = dev.read_config()
            config = bytearray(config_data)

            # Find the KeyClick instruction for this key
            # For now, scan for the bytecode and modify in place
            # Key0 is at a fixed position, others at pointer table offsets

            # Find all KeyClick/MouseClick instructions (0x1b and 0x1c share format)
            keyclicks = []
            for i in range(len(config) - 7):
                if config[i] in (0x1B, 0x1C):
                    # Check for the delay pattern: XX 00 14 00 14 or XX 00 00 14 00
                    if ((i + 5 < len(config)) and
                        (config[i + 3] == 0x14 or config[i + 4] == 0x14 or
                         config[i + 2] == 0x14)):
                        keyclicks.append(i)

            if key_index < len(keyclicks):
                offset = keyclicks[key_index]
                old_opcode = config[offset]
                old_kc = config[offset + 5]
                # Bytecode format: [opcode] [00] [press_hi] [press_lo] [rel_hi] [rel_lo] [keycode] [repeat]
                # Keycode is at opcode+5 (NOT +6)
                # Also fix execution prefix (byte before opcode) to single
                if offset > 0:
                    config[offset - 1] = 0x01  # single execution
                config[offset] = 0x1B          # KeyClick opcode
                config[offset + 1] = 0x00
                config[offset + 2] = 0x14      # press delay 20ms hi
                config[offset + 3] = 0x00      # press delay 20ms lo
                config[offset + 4] = 0x14      # release delay 20ms hi
                config[offset + 5] = keycode   # HID keycode
                config[offset + 6] = 0x01      # repeat 1
                config[offset + 7] = 0x00      # terminator
                old_name = name_from_keycode(old_kc) if old_opcode == 0x1B else f"Mouse(0x{old_kc:02x})"
                print(f"Key{key_index}: {old_name} -> {key_name} (0x{keycode:02x})")

                # Upload modified config
                dev.write_config(bytes(config))
                print("Uploaded successfully!")
            else:
                print(f"Key{key_index} not found in config (only {len(keyclicks)} KeyClick instructions found)")
                return 1

    except DeviceNotFoundError as e:
        print(f"Error: {e}")
        return 1
    return 0


def main():
    parser = argparse.ArgumentParser(
        prog="kpx6b-cli",
        description="KPX6B Macropad Configuration Tool",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # status
    sub.add_parser("status", help="Check if device is connected")

    # dump
    dump_p = sub.add_parser("dump", help="Read and display current config")
    dump_p.add_argument("--hex", action="store_true", help="Show hex dump")

    # set-key
    sk = sub.add_parser("set-key", help="Set a key to a keyboard character")
    sk.add_argument("index", type=int, help="Key index (0-11)")
    sk.add_argument("key", type=str, help="Key name (A, B, ENTER, F1, etc.)")

    args = parser.parse_args()

    handlers = {
        "status": cmd_status,
        "dump": cmd_dump,
        "set-key": cmd_set_key,
    }

    return handlers[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
