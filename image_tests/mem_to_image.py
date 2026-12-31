"""Reconstruct RGB pixels from three ModelSim hexadecimal RAM dumps.

Export each RAM with:
  mem save -outfile RAMmemR.mem -format hex -noaddress -startaddress 0 -endaddress 255 -wordsperline 1 <memory_path>

Run from the repository root:
  python image_tests/mem_to_image.py simulation/run_birds

The current VHDL Conv_Arr_2_stdV packs pixel 0 into the least significant
byte. A hexadecimal memory dump prints the most significant byte first,
so the default decoder reverses bytes within EACH row, not row order.
Use --msb-first only for a dump whose leftmost byte is pixel 0.
"""
from pathlib import Path
import argparse
import re

WIDTH = HEIGHT = 256
HEX_DIGITS = WIDTH * 2


def read_channel(path: Path, *, msb_first: bool = False) -> bytes:
    words = []
    for line_no, line in enumerate(path.read_text(encoding="ascii").splitlines(), 1):
        # ModelSim may include comment headers; reject unrecognized data.
        line = line.split("//", 1)[0].split("#", 1)[0].strip()
        if not line:
            continue
        for token in line.split():
            if not re.fullmatch(r"[0-9a-fA-F]{1,512}", token):
                raise ValueError(
                    f"{path}:{line_no}: invalid hexadecimal word {token[:40]!r}; "
                    "check export format and uninitialized X/U/Z values."
                )
            if len(words) >= HEIGHT:
                raise ValueError(f"{path}: more than {HEIGHT} memory words")
            row = bytes.fromhex(token.zfill(HEX_DIGITS))
            words.append(row if msb_first else row[::-1])
    if len(words) != HEIGHT:
        raise ValueError(f"{path}: expected {HEIGHT} rows, found {len(words)}")
    return b"".join(words)


def reconstruct(directory: Path, output: Path, *, msb_first: bool = False) -> None:
    from PIL import Image

    channels = []
    for color in "RGB":
        path = directory / f"RAMmem{color}.mem"
        data = read_channel(path, msb_first=msb_first)
        channels.append(data)
        print(f"{path.name}: {HEIGHT} x {WIDTH}, min={min(data)}, max={max(data)}")
        if len(set(data)) == 1:
            print(f"WARNING: channel {color} is constant; verify RAM writes/ROM initialization.")

    # Merge three planar channels to interleaved RGB bytes (R,G,B for each pixel).
    rgb = bytearray(WIDTH * HEIGHT * 3)
    for i, channel in enumerate(channels):
        rgb[i::3] = channel
    output.parent.mkdir(parents=True, exist_ok=True)
    Image.frombytes("RGB", (WIDTH, HEIGHT), bytes(rgb)).save(output)
    raw = output.with_suffix(".raw")
    raw.write_bytes(rgb)
    print(f"Saved {output}")
    print(f"Saved {raw} ({len(rgb)} bytes)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mem_dir", type=Path, help="Folder containing RAMmemR/G/B.mem")
    parser.add_argument("--output", type=Path, default=None, help="Output PNG path")
    parser.add_argument("--msb-first", action="store_true", help="Do not reverse per-row byte order")
    args = parser.parse_args()
    output = args.output or args.mem_dir / "Birds_256_filtered.png"
    reconstruct(args.mem_dir, output, msb_first=args.msb_first)


if __name__ == "__main__":
    main()
