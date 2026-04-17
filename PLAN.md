# KPX6B Linux Config Tool — Implementation Plan

## Context

We've spent two sessions reverse-engineering the KeyPad++ KPX6B macropad's USB HID protocol. All 30 opcodes, the pointer table layout, RGB format, image format, knob events, and both upload/download protocols are decoded. A proof-of-concept Python script at `~/kpx6b_upload.py` successfully changed a key assignment from Linux. Now we need to build a proper tool.

## Project: `~/Claude/kpx6b/`

### Structure

```
~/Claude/kpx6b/
├── .gitignore
├── README.md
├── requirements.txt
├── CLAUDE.md
├── run.py                      # Web UI entry: uvicorn on port 8420
│
├── kpx6b/                      # Core library
│   ├── __init__.py
│   ├── constants.py             # VID/PID, commands, opcodes, sizes
│   ├── protocol.py              # Pack/unpack 64-byte HID packets
│   ├── device.py                # HID device context manager (discover, open, send, recv)
│   ├── bytecode.py              # Encode/decode 30 action opcodes
│   ├── config.py                # DeviceConfig: header + RGB + pointer table + bytecode
│   ├── image.py                 # PNG/BMP → RGB565 conversion (160x80)
│   └── keycodes.py              # HID keycode ↔ name lookup
│
├── cli/
│   ├── __init__.py
│   └── main.py                  # argparse CLI: set-key, set-rgb, dump, status, etc.
│
├── web/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app
│   ├── api/
│   │   ├── __init__.py
│   │   ├── device_routes.py     # /api/device/status, reconnect, upload
│   │   ├── config_routes.py     # /api/config (get/put keys, RGB)
│   │   └── image_routes.py      # /api/image (upload PNG for OLED)
│   └── static/
│       ├── index.html           # Visual keypad layout editor
│       ├── app.js               # Vanilla JS, fetch-based
│       └── style.css            # Dark theme
│
├── tests/
│   ├── test_bytecode.py         # Opcode encode/decode round-trips
│   ├── test_config.py           # Config serialization
│   ├── test_image.py            # RGB565 conversion
│   └── test_protocol.py         # Packet framing
│
└── examples/
    └── set_all_keys.py          # Port of the working POC
```

### Key Decisions

| Decision | Choice | Why |
|----------|--------|-----|
| Device management | Context manager | Clean for CLI (open-use-close) and web (lifespan-scoped) |
| Web frontend | Vanilla HTML/JS/CSS | No build step, works on Pi, lightweight |
| Config model | Python dataclasses | Simple, JSON-serializable, no ORM |
| Pointer table | Rebuild on every `to_binary()` | Avoids offset tracking bugs |
| CLI framework | argparse | Zero extra deps |
| Python | 3.13 (system) | Already installed |

### Dependencies

```
hidapi>=0.14.0
fastapi>=0.115.0
uvicorn[standard]>=0.32.0
pillow>=10.0.0
```

### Build Order

1. **`kpx6b/constants.py`** + **`kpx6b/keycodes.py`** — pure data, no deps
2. **`kpx6b/protocol.py`** — packet framing (port from POC)
3. **`kpx6b/device.py`** — HID connection (port from POC)
4. **`kpx6b/bytecode.py`** — opcode encoder/decoder (the core complexity)
5. **`kpx6b/config.py`** — config builder with pointer table
6. **`kpx6b/image.py`** — RGB565 conversion
7. **`cli/main.py`** — CLI wrapping the library
8. **`web/`** — FastAPI + visual editor
9. **Tests** — alongside each module
10. **GitHub repo** — init, push, README

### Verification

1. `python -m cli.main status` — confirms device detection
2. `python -m cli.main set-key 0 A` — sets Key0 to A, press it in text editor
3. `python -m cli.main set-key 0 B` — changes to B, verify
4. `python -m cli.main dump` — reads config from device, prints JSON
5. `python run.py` — open http://localhost:8420, click a key, change assignment, click upload
6. `pytest tests/` — all pass without hardware

### Reference Files

- POC: `~/kpx6b_upload.py` (working upload code)
- RE docs: `~/Documents/RemoteVault/02_Areas/Homelab/KPX6B Reverse Engineering/`
- Captures: `~/Documents/KPX6B_USB_Captures/`
- Device protocol: `KPX6B - Complete Protocol Reference.md` in vault
