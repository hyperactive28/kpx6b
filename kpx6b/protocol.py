"""Low-level USB HID packet framing for the KPX6B protocol."""

from .constants import PACKET_SIZE, PAYLOAD_SIZE, REPORT_ID


def pack_packet(cmd: int, seq: int, flags: int, payload: bytes = b"") -> bytes:
    """Build a 65-byte HID packet (report ID + 64 data bytes).

    Args:
        cmd: Command byte (e.g., CMD_PREPARE, CMD_CONFIG)
        seq: Packet sequence number (0-255, wraps)
        flags: Flags byte (0x01 = last packet, 0x00 = more to come)
        payload: Up to 60 bytes of payload data

    Returns:
        65 bytes: [report_id=0x00] [cmd] [seq_lo] [seq_hi=0] [flags] [payload...]
    """
    packet = bytearray(PACKET_SIZE + 1)  # +1 for report ID
    packet[0] = REPORT_ID
    packet[1] = cmd
    packet[2] = seq & 0xFF
    packet[3] = (seq >> 8) & 0xFF
    packet[4] = flags
    payload_bytes = payload[:PAYLOAD_SIZE]
    packet[5:5 + len(payload_bytes)] = payload_bytes
    return bytes(packet)


def unpack_packet(data: bytes | list[int]) -> tuple[int, int, int, bytes]:
    """Parse a 64-byte response into (cmd, seq, flags, payload).

    Args:
        data: 64 bytes from hid.read()

    Returns:
        Tuple of (cmd, seq, flags, payload_60_bytes)
    """
    if isinstance(data, list):
        data = bytes(data)
    cmd = data[0]
    seq = data[1] | (data[2] << 8)
    flags = data[3]
    payload = data[4:PACKET_SIZE]
    return cmd, seq, flags, payload


def chunk_payload(data: bytes, chunk_size: int = PAYLOAD_SIZE) -> list[bytes]:
    """Split data into chunks for multi-packet commands.

    Args:
        data: Arbitrary-length data to split
        chunk_size: Max bytes per chunk (default 60)

    Returns:
        List of byte chunks, each <= chunk_size bytes.
        Last chunk may be shorter.
    """
    chunks = []
    for i in range(0, len(data), chunk_size):
        chunk = data[i:i + chunk_size]
        chunks.append(chunk)
    if not chunks:
        chunks.append(b"")
    return chunks
