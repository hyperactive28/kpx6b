"""USB HID device connection and communication for the KPX6B."""

import time
import hid

from .constants import (
    VID, PID, INTERFACE, PASSWORD, PACKET_SIZE,
    CMD_PREPARE, CMD_SIZE, CMD_SCREEN_META, CMD_CONFIG,
    CMD_FINALIZE, CMD_PICTURES, CMD_HANDSHAKE,
    RESP_DEVICE_INFO, RESP_STATUS, RESP_CONFIG,
    RESP_UPLOAD_COMPLETE, RESP_PICTURES,
)
from .protocol import pack_packet, unpack_packet, chunk_payload


class DeviceNotFoundError(Exception):
    pass


class DeviceError(Exception):
    pass


class KPX6BDevice:
    """Context manager for KPX6B USB HID communication.

    Usage:
        with KPX6BDevice() as dev:
            config = dev.read_config()
            dev.write_config(config_binary, screen_data)
    """

    def __init__(self, path: bytes | None = None):
        self._path = path
        self._device: hid.device | None = None

    def __enter__(self) -> "KPX6BDevice":
        if self._path is None:
            self._path = self.find_device()
        self._device = hid.device()
        self._device.open_path(self._path)
        self._device.set_nonblocking(0)
        return self

    def __exit__(self, *exc) -> None:
        if self._device:
            self._device.close()
            self._device = None

    @property
    def connected(self) -> bool:
        return self._device is not None

    @staticmethod
    def find_device() -> bytes:
        """Discover the KPX6B on USB, return the path for interface 2."""
        for dev in hid.enumerate(VID, PID):
            if dev["interface_number"] == INTERFACE:
                return dev["path"]
        raise DeviceNotFoundError(
            f"KPX6B not found (VID={VID:#06x}, PID={PID:#06x}, interface={INTERFACE}). "
            "Is it plugged in? Check udev rules."
        )

    def send(self, cmd: int, seq: int, flags: int, payload: bytes = b"") -> None:
        """Send one 64-byte packet to the device."""
        packet = pack_packet(cmd, seq, flags, payload)
        self._device.write(packet)
        time.sleep(0.008)  # inter-packet delay

    def recv(self, timeout_ms: int = 500) -> tuple[int, int, int, bytes] | None:
        """Read one 64-byte response. Returns None on timeout."""
        data = self._device.read(PACKET_SIZE, timeout_ms=timeout_ms)
        if not data:
            return None
        return unpack_packet(data)

    def send_chunked(self, cmd: int, data: bytes, last_flag: int = 0x01) -> None:
        """Send data in 60-byte chunks with sequential packet numbers."""
        chunks = chunk_payload(data)
        for i, chunk in enumerate(chunks):
            is_last = 0x01 if i == len(chunks) - 1 else 0x00
            self.send(cmd, i, is_last if last_flag else 0x00, chunk)

    def read_config(self) -> tuple[bytes, bytes, dict]:
        """Read full config from device (upload protocol).

        Returns:
            (config_data, picture_data, device_info)
        """
        # Send handshake with password
        password_payload = bytearray(60)
        password_payload[:6] = PASSWORD
        self.send(CMD_HANDSHAKE, 0, 0x01, bytes(password_payload))

        # Read all responses until RESP_UPLOAD_COMPLETE
        config_data = bytearray()
        picture_data = bytearray()
        device_info = {}

        while True:
            resp = self.recv(timeout_ms=1000)
            if resp is None:
                break

            cmd, seq, flags, payload = resp

            if cmd == RESP_DEVICE_INFO:
                device_info["memory_size"] = (payload[2] << 8) | payload[3]
                device_info["raw"] = payload

            elif cmd == RESP_STATUS:
                device_info["status"] = payload

            elif cmd == RESP_CONFIG:
                config_data.extend(payload)

            elif cmd == RESP_PICTURES:
                picture_data.extend(payload)

            elif cmd == RESP_UPLOAD_COMPLETE:
                break

        return bytes(config_data), bytes(picture_data), device_info

    def write_config(
        self,
        config_data: bytes,
        screen_meta: bytes | None = None,
        picture_data: bytes | None = None,
    ) -> None:
        """Write config to device (download protocol).

        Args:
            config_data: Full config binary (header + RGB + pointer table + bytecode)
            screen_meta: 0x0b screen metadata (540 bytes). None = send zeros.
            picture_data: 0x0e OLED images. None = skip pictures.
        """
        total_size = len(config_data)

        # Phase 1: Prepare
        prepare_payload = bytearray(60)
        prepare_payload[0] = 0x02
        self.send(CMD_PREPARE, 0, 0x01, bytes(prepare_payload))
        time.sleep(0.1)

        # Drain any response
        self.recv(timeout_ms=300)

        # Phase 2: Set config size
        size_payload = bytearray(60)
        size_payload[0] = 0x02
        size_payload[1] = 0x00
        size_payload[2] = (total_size >> 8) & 0xFF
        size_payload[3] = total_size & 0xFF
        self.send(CMD_SIZE, 0, 0x01, bytes(size_payload))

        # Phase 3: Screen metadata (9 packets)
        if screen_meta is None:
            screen_meta = bytes(540)
        self.send_chunked(CMD_SCREEN_META, screen_meta)

        # Phase 4: Config data
        self.send_chunked(CMD_CONFIG, config_data)

        # Phase 5: Pictures (optional)
        if picture_data:
            self.send_chunked(CMD_PICTURES, picture_data)

        # Phase 6: Finalize
        finalize_payload = bytearray(60)
        finalize_payload[0] = 0x02
        finalize_payload[1] = 0x00
        finalize_payload[2] = (total_size >> 8) & 0xFF
        finalize_payload[3] = total_size & 0xFF
        self.send(CMD_FINALIZE, 0, 0x01, bytes(finalize_payload))
        time.sleep(0.1)
