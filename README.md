# FPGA RGB Median Filter

256 × 256 RGB image filtering on the Intel/Altera DE2-115, Cyclone IV E
(EP4CE115F29C7), with a 50 MHz board clock. Input images use 5% salt-and-pepper noise.
The algorithm calculates the median of the three row medians of a 3 × 3 mask
(**median of medians**, not necessarily the exact median of nine).

## Project layout

- `src/` — original synthesizable RGB datapath, FSM, conversion package, IP
  wrappers and core testbench.
- `run/yulian.qpf` — Quartus 18.1 project, including three separately compiled
  revisions (`yulian_red`, `yulian_green`, `yulian_blue`).
- `run/mem/` and `run/mem_view/` — Cyclone IV E memory wrappers, with the latter
  enabling runtime memory access through the In-System Memory Content Editor.
- `run/proj_top.vhd` and `run/tb_proj_top.vhd` — DE2-115 pin-level top and testbench.
- `run/output_files/` — supplied SOF files, compact Quartus reports, original
  RAM MIF exports and corrected reconstruction.
- `image_tests/` — Python noise generator and RAM dump decoder.
- `simulation/run_rgb.do` — ModelSim RTL simulation setup.
- [הוראות מפורטות בעברית](run/INSTRUCTIONS_HE.txt)

## Build and simulate

Open `run/yulian.qpf` in Quartus 18.1; select the desired color revision.
The supplied build reports show each revision using approximately 54% of logic
elements and 26% of block memory, with no negative slack. Only one color's
memories are exposed to the memory editor per revision. The three SOF files
are the original bitstreams included in the supplied archive, not newly built
artifacts; recompile if the synthesizable design or constraints change.

From the repository root in ModelSim Intel FPGA Edition:
```tcl
do simulation/run_rgb.do
```
Check `done=1` and ROM initialization, then locate the RAM arrays with
`mem list -r`. The script documents the MEM export commands. ModelSim and
Quartus have not been rerun here after the testbench and converter changes.

## Reconstruct and verify output

From the repository root:
```bash
python -m pip install -r requirements.txt
python image_tests/mem_to_image.py run/output_files --format mif --noisy-image image_tests/output/Birds_256/Birds_256_noisy.png --verify
```

The existing three RAM MIFs were decoded and checked against a separate NumPy
median-of-medians reference: **65,536/65,536 RGB pixels match exactly**.
The verified PNG, BMP, RAW and comparison are in `run/output_files/`.

The original hardware packs output column 0 into bits 7:0; exported words print
the most significant byte first. The previous image reconstruction treated RAM
words as if column 0 were the most significant byte, causing horizontal
mirroring. The Python and VHDL decoders now reverse each RAM row's byte order,
but leave ROM rows and vertical address order unchanged. The synthesizable
datapath and controller are preserved so this correction is compatible with
the supplied bitstreams. The MIF files themselves are not modified.

For ModelSim MEM files instead:
```bash
python image_tests/mem_to_image.py simulation/run_birds --format mem --noisy-image image_tests/output/Birds_256/Birds_256_noisy.png --verify
```

A VHDL-only MIF-to-RAW/BMP converter is also available in
`run/mif_to_raw.vhd`. Run its simulation with working directory `run/`.

![Original, noisy input, and corrected filtered image](run/output_files/Birds_256_comparison.png)

## Verification scope

The source archive's Quartus reports and memory dumps were inspected. The
corrected image has PSNR 23.95 dB versus the original, compared with 18.09 dB
for the noisy input (+5.86 dB). These checks establish that the supplied RAM
data matches the algorithm; they do not establish that a new board-programming
or ModelSim run was performed here.
