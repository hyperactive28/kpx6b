"""Image conversion for the KPX6B 0.96" OLED screen (160x80 RGB565)."""

from .constants import OLED_WIDTH, OLED_HEIGHT


def rgb888_to_rgb565(r: int, g: int, b: int) -> int:
    """Convert 24-bit RGB to 16-bit RGB565."""
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)


def rgb565_to_rgb888(pixel: int) -> tuple[int, int, int]:
    """Convert 16-bit RGB565 to 24-bit RGB."""
    r = ((pixel >> 11) & 0x1F) << 3
    g = ((pixel >> 5) & 0x3F) << 2
    b = (pixel & 0x1F) << 3
    return r, g, b


def png_to_rgb565(image_path: str, width: int = OLED_WIDTH, height: int = OLED_HEIGHT) -> bytes:
    """Load an image file, resize to OLED dimensions, convert to RGB565.

    Args:
        image_path: Path to PNG/BMP/JPG file
        width: Target width (default 160)
        height: Target height (default 80)

    Returns:
        Raw RGB565 bytes (big-endian), width*height*2 bytes
    """
    from PIL import Image

    img = Image.open(image_path).convert("RGB")
    img = img.resize((width, height), Image.LANCZOS)
    return pil_to_rgb565(img)


def pil_to_rgb565(img) -> bytes:
    """Convert a PIL Image to RGB565 big-endian bytes."""
    pixels = img.load()
    width, height = img.size
    data = bytearray(width * height * 2)

    for y in range(height):
        for x in range(width):
            r, g, b = pixels[x, y][:3]
            pixel = rgb888_to_rgb565(r, g, b)
            offset = (y * width + x) * 2
            data[offset] = (pixel >> 8) & 0xFF      # high byte
            data[offset + 1] = pixel & 0xFF          # low byte

    return bytes(data)


def rgb565_to_png(data: bytes, width: int = OLED_WIDTH, height: int = OLED_HEIGHT) -> "Image":
    """Convert RGB565 bytes back to a PIL Image."""
    from PIL import Image

    img = Image.new("RGB", (width, height))
    pixels = img.load()

    for y in range(height):
        for x in range(width):
            offset = (y * width + x) * 2
            if offset + 1 < len(data):
                pixel = (data[offset] << 8) | data[offset + 1]
                pixels[x, y] = rgb565_to_rgb888(pixel)

    return img
