"""Reconstruct RGB images from ModelSim MEM hex dumps or Quartus RAM MIFs.

RAM words are 2048 bits, one per row. The core's Conv_Arr_2_stdV stores the
first pixel in bits 7:0; exported words print the MSB first. Reverse bytes
within each RAM word, not the order of rows and not the bits within a byte.
ROM initialization files have the opposite (MSB-first) packing.

Examples, from repository root:
  python image_tests/mem_to_image.py run/output_files --format mif
  python image_tests/mem_to_image.py simulation/run_birds --format mem
  python image_tests/mem_to_image.py run/output_files --format mif --noisy-image image_tests/output/Birds_256/Birds_256_noisy.png --verify
"""
from pathlib import Path
import argparse
import re

WIDTH = HEIGHT = 256
WORD_BITS = WIDTH * 8
HEX_DIGITS = WIDTH * 2
CHANNELS = ("red", "green", "blue")
RADIX = {"BIN": 2, "OCT": 8, "DEC": 10, "UNS": 10, "HEX": 16}


def decode_word(token, base, *, msb_first=False):
    valid = {2: r"[01]+", 16: r"[0-9a-fA-F]+"}
    if base not in valid or not re.fullmatch(valid[base], token):
        raise ValueError(f"Invalid data word: {token[:40]!r}; expected BIN or HEX, no X/U/Z values")
    if len(token) > (WORD_BITS if base == 2 else HEX_DIGITS):
        raise ValueError(f"Data word exceeds {WORD_BITS} bits")
    row = int(token, base).to_bytes(WIDTH, "big")
    return row if msb_first else row[::-1]


def read_mem(path: Path, *, msb_first=False) -> bytes:
    """Read -format hex -noaddress, with one or more whole words per line."""
    words = []
    for line_no, line in enumerate(path.read_text(encoding="ascii").splitlines(), 1):
        line = line.split("//", 1)[0].split("#", 1)[0].strip()
        for token in line.split():
            try:
                words.append(decode_word(token, 16, msb_first=msb_first))
            except ValueError as error:
                raise ValueError(f"{path}:{line_no}: {error}") from error
            if len(words) > HEIGHT:
                raise ValueError(f"{path}: more than {HEIGHT} memory words")
    if len(words) != HEIGHT:
        raise ValueError(f"{path}: expected {HEIGHT} rows, found {len(words)}")
    return b"".join(words)


def read_mif(path: Path, *, msb_first=False) -> bytes:
    """Read BIN/HEX MIF data and BIN/OCT/DEC/UNS/HEX addresses, including ranges."""
    text = path.read_text(encoding="ascii")
    text = re.sub(r"%.*?%", "", text, flags=re.S)
    text = re.sub(r"--[^\n]*", "", text)
    match = re.fullmatch(r"(.*?)\bCONTENT\s+BEGIN\s+(.*?)\bEND\s*;\s*", text, re.I | re.S)
    if not match:
        raise ValueError(f"{path}: missing valid CONTENT BEGIN ... END;")
    header, body = match.groups()
    fields = dict((key.upper(), value.upper()) for key, value in
                  re.findall(r"([A-Z_]+)\s*=\s*(\w+)\s*;", header, re.I))
    if fields.get("WIDTH") != str(WORD_BITS) or fields.get("DEPTH") != str(HEIGHT):
        raise ValueError(f"{path}: expected WIDTH={WORD_BITS}; DEPTH={HEIGHT};")
    addr_base = RADIX.get(fields.get("ADDRESS_RADIX"))
    data_base = RADIX.get(fields.get("DATA_RADIX"))
    if addr_base is None or data_base not in (2, 16):
        raise ValueError(f"{path}: unsupported or absent address/data radix")
    rows = {}
    for statement in body.split(";"):
        if not statement.strip():
            continue
        pair = statement.strip().split(":")
        if len(pair) != 2:
            raise ValueError(f"{path}: malformed memory statement")
        addr, token = (part.strip() for part in pair)
        interval = re.fullmatch(r"\[\s*(\w+)\s*\.\.\s*(\w+)\s*\]", addr)
        try:
            start, stop = (tuple(int(v, addr_base) for v in interval.groups())
                           if interval else (int(addr, addr_base), int(addr, addr_base)))
        except ValueError as error:
            raise ValueError(f"{path}: malformed address {addr!r}") from error
        if not 0 <= start <= stop < HEIGHT:
            raise ValueError(f"{path}: address range outside 0..{HEIGHT - 1}: {addr}")
        row = decode_word(token, data_base, msb_first=msb_first)
        for index in range(start, stop + 1):
            if index in rows:
                raise ValueError(f"{path}: duplicate address {index}")
            rows[index] = row
    if len(rows) != HEIGHT:
        raise ValueError(f"{path}: expected {HEIGHT} rows, found {len(rows)}")
    return b"".join(rows[i] for i in range(HEIGHT))


# Backward-compatible entry point for earlier callers (MEM).
read_channel = read_mem


def get_paths(directory, kind):
    if kind == "mif":
        return [directory / f"{name}.mif" for name in CHANNELS]
    return [directory / f"RAMmem{color}.mem" for color in "RGB"]


def choose_format(directory, kind):
    if kind != "auto":
        return kind
    options = [fmt for fmt in ("mif", "mem") if all(p.is_file() for p in get_paths(directory, fmt))]
    if len(options) != 1:
        raise ValueError("Provide exactly one complete set of red/green/blue.mif or "
                         "RAMmemR/G/B.mem; use --format to choose when both exist.")
    return options[0]


def read_rgb(directory, kind="auto", *, msb_first=False):
    directory = Path(directory)
    kind = choose_format(directory, kind)
    reader = read_mif if kind == "mif" else read_mem
    rgb = bytearray(WIDTH * HEIGHT * 3)
    for i, path in enumerate(get_paths(directory, kind)):
        data = reader(path, msb_first=msb_first)
        print(f"{path.name}: {HEIGHT} x {WIDTH}, min={min(data)}, max={max(data)}")
        if min(data) == max(data):
            print(f"WARNING: channel {CHANNELS[i]} is constant; verify RAM/ROM.")
        rgb[i::3] = data
    return bytes(rgb), kind


def verify_filter(result, noisy):
    """Independent reference for the actual row-median-of-medians algorithm."""
    import numpy as np
    src = np.asarray(noisy, dtype=np.uint8)
    pad = np.pad(src, ((1, 1), (1, 1), (0, 0)), mode="edge")
    windows = np.lib.stride_tricks.sliding_window_view(pad, (3, 3), axis=(0, 1))
    reference = np.median(np.median(windows, axis=-1), axis=-1).astype(np.uint8)
    exact = np.all(np.asarray(result) == reference, axis=2)
    count = int(exact.sum())
    print(f"Median-of-medians verification: {count}/{HEIGHT * WIDTH} RGB pixels match")
    if count != HEIGHT * WIDTH:
        raise ValueError("Output does not exactly match the software reference"
                         "; verify simulation timing, memory contents and byte order.")


def reconstruct(directory, output=None, *, kind="auto", msb_first=False, noisy_image=None, verify=False):
    from PIL import Image

    rgb, kind = read_rgb(directory, kind, msb_first=msb_first)
    output = Path(output) if output else Path(directory) / (
        "result.png" if kind == "mif" else "Birds_256_filtered.png")
    if output.suffix.lower() not in (".png", ".bmp"):
        raise ValueError("Choose a .png or .bmp output path")
    filtered = Image.frombytes("RGB", (WIDTH, HEIGHT), rgb)
    noisy = None
    if noisy_image:
        with Image.open(noisy_image) as source:
            noisy = source.convert("RGB")
        if noisy.size != filtered.size:
            raise ValueError("Noisy image must be 256 x 256")
    if verify:
        if noisy is None:
            raise ValueError("--verify requires --noisy-image")
        verify_filter(filtered, noisy)

    output.parent.mkdir(parents=True, exist_ok=True)
    for path in {output, output.with_suffix(".bmp"), output.with_suffix(".png")}:
        filtered.save(path)
        print(f"Saved {path}")
    raw = output.with_suffix(".raw")
    raw.write_bytes(rgb)
    print(f"Saved {raw} ({len(rgb)} bytes)")
    if noisy is not None:
        comparison = Image.new("RGB", (2 * WIDTH + 8, HEIGHT), "white")
        comparison.paste(noisy, (0, 0))
        comparison.paste(filtered, (WIDTH + 8, 0))
        comparison.save(output.parent / "compare.bmp")
        print(f"Saved {output.parent / 'compare.bmp'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mem_dir", type=Path, help="Folder containing three RAM memory dumps")
    parser.add_argument("--format", choices=("auto", "mif", "mem"), default="auto")
    parser.add_argument("--output", type=Path, help="Output PNG or BMP path")
    parser.add_argument("--msb-first", action="store_true", help="Do not reverse bytes within each row")
    parser.add_argument("--noisy-image", type=Path, help="Optional comparison image")
    parser.add_argument("--verify", action="store_true", help="Compare every pixel against the Python median-of-medians reference")
    args = parser.parse_args()
    reconstruct(args.mem_dir, args.output, kind=args.format, msb_first=args.msb_first,
                noisy_image=args.noisy_image, verify=args.verify)


if __name__ == "__main__":
    main()
