"""Run from repository root: python -m unittest discover -s tests -v"""
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "image_tests"))
from pixel_format import WIDTH, HEIGHT, PIXEL_BITS, WORD_BITS, HEX_DIGITS, quantize_rgb, expand_rgb, median_of_medians_5bit
from mem_to_image import decode_word, read_mem, read_mif, read_rgb, verify_filter


class TestPixelFormat(unittest.TestCase):
    def test_quantization_and_expansion(self):
        p = np.arange(256, dtype=np.uint8)
        q = quantize_rgb(p)
        self.assertTrue(np.array_equal(q, p // 8))
        self.assertEqual(int(q[-1]), 31)
        expanded = expand_rgb(q)
        self.assertEqual(int(expanded[0]), 0)
        self.assertEqual(int(expanded[-1]), 255)
        self.assertTrue(np.array_equal(quantize_rgb(expanded), q))

    def test_input_rom_matches_original_noise(self):
        base = ROOT / "image_tests/output/Birds_256"
        src = np.asarray(Image.open(base / "Birds_256_noisy.png").convert("RGB"))
        expected = expand_rgb(quantize_rgb(src))
        for rgb, color in enumerate("RGB"):
            name = f"ROMmem{color}.mif"
            f1 = base / "mif" / name
            f2 = ROOT / "run" / name
            self.assertEqual(f1.read_bytes(), f2.read_bytes())
            arr = np.frombuffer(read_mif(f1, msb_first=True), np.uint8).reshape(HEIGHT, WIDTH)
            np.testing.assert_array_equal(arr, expected[:, :, rgb])

    def test_ram_packing_hex_and_bin(self):
        values = np.arange(WIDTH, dtype=np.uint8) % 32
        # VHDL stores pixel 0 in LSBs.
        bin_word = "".join(f"{int(v):05b}" for v in values[::-1])
        hex_word = f"{int(bin_word,2):0{HEX_DIGITS}x}"
        self.assertEqual(len(bin_word), WORD_BITS)
        self.assertEqual(len(hex_word), 320)
        self.assertEqual(decode_word(bin_word, 2), expand_rgb(values).tobytes())
        self.assertEqual(decode_word(hex_word, 16), expand_rgb(values).tobytes())
        with self.assertRaises(ValueError):
            decode_word("x"*320, 16)

    def test_roundtrip_reference_ram(self):
        base = ROOT / "image_tests/output/Birds_256"
        noisy = Image.open(base / "Birds_256_noisy.png").convert("RGB")
        codes, reference = median_of_medians_5bit(noisy)
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            for i, color in enumerate("RGB"):
                bins = ["".join(f"{int(v):05b}" for v in row[::-1]) for row in codes[:,:,i]]
                (p / f"RAMmem{color}.mem").write_text("\n".join(f"{int(w,2):0320x}" for w in bins))
                name = ("red","green","blue")[i]
                (p / f"{name}.mif").write_text(
                    "WIDTH=1280; DEPTH=256; ADDRESS_RADIX=HEX; DATA_RADIX=BIN; CONTENT BEGIN\n" +
                    "\n".join(f"{j:02X}: {w};" for j,w in enumerate(bins)) + "\nEND;\n")
            for fmt in ("mem","mif"):
                decoded,_ = read_rgb(p, fmt)
                self.assertEqual(decoded, reference.tobytes())
                verify_filter(Image.frombytes("RGB",(WIDTH,HEIGHT),decoded), noisy)

    def test_reject_legacy_width(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"legacy.mif"
            path.write_text("WIDTH=2048; DEPTH=256; ADDRESS_RADIX=HEX; DATA_RADIX=HEX; CONTENT BEGIN\n[00..FF]:0;\nEND;")
            with self.assertRaises(ValueError):
                read_mif(path)

if __name__ == "__main__":
    unittest.main()
