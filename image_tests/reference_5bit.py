"""Generate a software-only reference result (not a ModelSim/FPGA result)."""
from pathlib import Path
import argparse
import json
import numpy as np
from PIL import Image
from pixel_format import WIDTH, HEIGHT, PIXEL_BITS, WORD_BITS, quantize_rgb, expand_rgb, median_of_medians_5bit

BASE = Path(__file__).resolve().parent / "output" / "Birds_256"

def psnr(image, original):
    mse = float(np.mean((np.asarray(image, dtype=np.float64) - original.astype(np.float64)) ** 2))
    return float("inf") if mse == 0.0 else float(10 * np.log10(255 ** 2 / mse))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--noisy", type=Path, default=BASE / "Birds_256_noisy.png")
    parser.add_argument("--original", type=Path, default=BASE / "Birds_256_original.bmp")
    parser.add_argument("--output-dir", type=Path, default=BASE / "reference_5bit")
    args = parser.parse_args()
    noisy = np.asarray(Image.open(args.noisy).convert("RGB"), dtype=np.uint8)
    original = np.asarray(Image.open(args.original).convert("RGB"), dtype=np.uint8)
    if noisy.shape != (HEIGHT, WIDTH, 3) or original.shape != noisy.shape:
        raise ValueError("Expected 256x256 RGB images")
    filtered_codes, filtered = median_of_medians_5bit(noisy)
    q_noisy = expand_rgb(quantize_rgb(noisy))
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    Image.fromarray(q_noisy).save(out / "noisy_quantized_5bit.png")
    Image.fromarray(filtered).save(out / "expected_filtered_5bit.png")
    metrics = {
        "source": "Python software reference only; not a hardware result",
        "bits_per_channel": PIXEL_BITS,
        "rom_word_bits": WORD_BITS,
        "noisy_8bit_psnr_db": psnr(noisy, original),
        "noisy_5bit_psnr_db": psnr(q_noisy, original),
        "expected_filtered_5bit_psnr_db": psnr(filtered, original),
    }
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metrics, indent=2))

if __name__ == "__main__":
    main()
