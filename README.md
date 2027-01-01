# FPGA RGB Median Filter — 5-bit per channel

256 × 256 RGB image filtering on Terasic DE2-115 / Cyclone IV E
(EP4CE115F29C7), with a 50 MHz board clock. The FPGA now uses **5 bits per color
channel (RGB555)**, while input/output image files remain standard 8-bit RGB.
The filter is the median of the three row medians of a 3 × 3 mask, not the
exact median of nine values.

## Data format and resource reduction

| Quantity | Original 8-bit design | Current 5-bit design |
|---|---:|---:|
| Bits per channel | 8 | 5 |
| Levels per channel | 256 | 32 |
| Row width per channel | 2048 bits | 1280 bits |
| Row vector index | 2047 downto 0 | 1279 downto 0 |
| Row addresses | 8 bits | 8 bits |
| ROM or RAM depth | 256 | 256 |
| Logical bits per ROM/RAM | 524288 | 327680 |
| Logical bits per ROM+RAM pair | 1048576 | 655360 |

Logical memory payload falls by **37.5%**. Actual logic-element usage, physical
M9K allocation and timing must be determined by a new Quartus compilation.

Quantization keeps each color's five most significant bits: `q = p >> 3`.
For display, the 5-bit channel is expanded to an 8-bit byte by
`p_display = (q << 3) | (q >> 2)`. Black and white remain 0 and 255.
ROM words store column 0 at the MSB end; RAM words store column 0 at bits 4:0.
The decoders reverse the order of *5-bit pixel groups* when reading RAM, never
the bits inside a pixel or the vertical order of rows.

## Project layout

- `src/` — VHDL data path, FSM, RGB core, package, memory IP wrappers and testbench.
- `run/yulian.qpf` — Quartus 18.1 project with three color revisions:
  `yulian_red`, `yulian_green`, `yulian_blue`.
- `run/mem/` and `run/mem_view/` — Cyclone IV E memory wrappers; the latter
  enables In-System Memory Content Editor. All wrappers and component
  declarations now use 1280-bit data and retain 8-bit addresses.
- `run/ROMmemR.mif`, `run/ROMmemG.mif`, `run/ROMmemB.mif` — 5-bit input ROMs.
- `run/proj_top.vhd`, `run/tb_proj_top.vhd` — board top and 50 MHz testbench.
- `image_tests/Birds_256.py` — noise generation and conversion of 8-bit RAW to
  5-bit ROM MIF.
- `image_tests/pixel_format.py` — shared quantization and reference model.
- `image_tests/mem_to_image.py` — decode 1280-bit RAM MIF or MEM to PNG/BMP/RAW.
- `run/mif_to_raw.vhd` — optional VHDL MIF-to-RAW/BMP converter.
- `simulation/run_rgb.do` — ModelSim RTL simulation setup.
- `tests/test_5bit_pipeline.py` — software validation.
- [הוראות עבודה מפורטות בעברית](run/INSTRUCTIONS_HE.txt)

## IMPORTANT: rebuild before programming

The previous 8-bit SOF files, RAM dumps and compilation reports are **not
compatible** with this design. They have been removed from the active output
directory and remain available in the previous
[8-bit baseline commit](https://github.com/yulianurinovsky-ops/FPGA-RGB-Median-Filter/tree/27233eb1be1e5f49f3e34ac49860b380625b8306).

Download or clone the updated repository into a **new** directory.
Open `run/yulian.qpf` using Quartus 18.1, select a color revision and compile.
Check the new Flow Summary and timing before programming its new SOF.
Repeat for the other color revisions. The board architecture and pin
assignments have not changed; each physical revision exposes one color
through JTAG. Do not assume all three color datapaths fit simultaneously.

## Simulate

From repository root in ModelSim Intel FPGA Edition:

```tcl
do simulation/run_rgb.do
```

Check ROM initialization, `done=1`, and RAM arrays of 256 × 1280 bits.
Follow the MEM export commands in the script and then use the decoder below.
The updated VHDL has not been recompiled in ModelSim or Quartus here.

## Python workflow

From repository root:

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python image_tests/reference_5bit.py
```

The existing noisy image and 8-bit RAW are preserved; the three 5-bit MIFs
were regenerated from the same input. To regenerate MIFs later:

```bash
python image_tests/Birds_256.py --raw image_tests/output/Birds_256/Birds_256_noisy.raw --output-dir image_tests/output/Birds_256/mif
```

Copy the three resulting MIFs into `run/` and recompile all three revisions.
Do not simply relabel an 8-bit MIF as 1280 bits.

After actual hardware execution, create `run/board_results/` and export
RAMR, RAMG and RAMB as `red.mif`, `green.mif`, and `blue.mif`. Then run:

```bash
python image_tests/mem_to_image.py run/board_results --format mif --noisy-image image_tests/output/Birds_256/Birds_256_noisy.png --verify
```

For ModelSim MEM files:
```bash
python image_tests/mem_to_image.py simulation/run_birds --format mem --noisy-image image_tests/output/Birds_256/Birds_256_noisy.png --verify
```

The decoder checks input dimensions and compares all RGB pixels with the
5-bit reference. The generated PNG/BMP/RAW are standard 8-bit RGB.

## Verification scope

The new input MIFs and synthetic reference RAM dumps pass the Python tests,
including 5-bit packing, HEX and BIN decoding, and all 65,536 RGB pixels.
The [expected filtered image](image_tests/output/Birds_256/reference_5bit/expected_filtered_5bit.png)
is a **software reference only**, not a measured FPGA or ModelSim result.
Its predicted PSNR is approximately 23.80 dB versus the original (the old
verified 8-bit output was 23.95 dB). See the reference metrics in the same folder.
New compilation, timing, simulation and physical board testing remain required.
