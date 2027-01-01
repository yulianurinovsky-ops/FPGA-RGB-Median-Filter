"""Shared 5-bit RGB channel representation for the FPGA project."""
import numpy as np

WIDTH = HEIGHT = 256
PIXEL_BITS = 5
LEVELS = 1 << PIXEL_BITS
WORD_BITS = WIDTH * PIXEL_BITS
HEX_DIGITS = (WORD_BITS + 3) // 4
ADDRESS_BITS = 8


def quantize_rgb(image):
    """Keep the five most significant bits of each 8-bit RGB channel."""
    return np.asarray(image, dtype=np.uint8) >> (8 - PIXEL_BITS)


def expand_rgb(image):
    """Expand 0..31 to displayable 0..255 by replicating the top three bits."""
    image = np.asarray(image, dtype=np.uint8)
    if np.any(image >= LEVELS):
        raise ValueError("Expected 5-bit values in 0..31")
    return (image << 3) | (image >> 2)


def median_of_medians_5bit(noisy_rgb):
    """Reference: quantize, apply 3x3 row medians, then expand for viewing."""
    src = quantize_rgb(noisy_rgb)
    if src.shape != (HEIGHT, WIDTH, 3):
        raise ValueError("Expected 256x256 RGB image")
    pad = np.pad(src, ((1, 1), (1, 1), (0, 0)), mode="edge")
    windows = np.lib.stride_tricks.sliding_window_view(pad, (3, 3), axis=(0, 1))
    filtered = np.median(np.median(windows, axis=-1), axis=-1).astype(np.uint8)
    return filtered, expand_rgb(filtered)
