# Start in repository root, then: do simulation/run_rgb.do
# Simulate the actual board wrapper at 50 MHz using the Cyclone IV E IPs.
# ModelSim Intel FPGA Edition (or mapped VHDL altera_mf library) is required.
set root [pwd]
set src [file join $root src]
set board [file join $root run]
if {![file exists [file join $board tb_proj_top.vhd]]} {
    error "Change directory to the FPGA-RGB-Median-Filter repository root first."
}
set simdir [file join $root simulation run_birds]
file mkdir $simdir
foreach name {ROMmemR.mif ROMmemG.mif ROMmemB.mif} {
    set source [file join $board $name]
    if {![file exists $source]} { error "Missing MIF: $source" }
    file copy -force $source [file join $simdir $name]
}
catch {quit -sim}
cd $simdir
if {![file isdirectory work]} { vlib work }
vmap work [file join $simdir work]

vcom -2008 -work work [file join $src Pix_conv_pack.vhd]
foreach name {ROM_RED.vhd ROM_GREEN.vhd ROM_BLUE.vhd RAM_RED.vhd RAM_GREEN.vhd RAM_BLUE.vhd} {
    vcom -2008 -work work [file join $board mem $name]
}
foreach name {control.vhd pipe.vhd rgb_system.vhd tb_rgb_system.vhd} {
    vcom -2008 -work work [file join $src $name]
}
foreach name {proj_top.vhd tb_proj_top.vhd} {
    vcom -2008 -work work [file join $board $name]
}

vsim -t ps -voptargs=+acc -L altera_mf work.tb_proj_top
add wave -radix binary /tb_proj_top/clk /tb_proj_top/rst /tb_proj_top/start /tb_proj_top/done
set core /tb_proj_top/dut/core
add wave -radix unsigned $core/rom_addr_r $core/ram_addr_r
add wave $core/buff_en_r $core/write_en_r
run 12 us
set done_value [examine -radix binary /tb_proj_top/done]
puts "DONE after simulation: $done_value"
puts "Memory instances (locate RAM_R, RAM_G, RAM_B arrays, each 256 x 1280):"
mem list -r $core

# The exact internal memory paths depend on the ModelSim library version.
# Verify ROM initialization and DONE before exporting.
# Example (replace <RED_RAM_ARRAY_PATH> with the actual memory path):
# mem save -outfile RAMmemR.mem -format hex -noaddress -startaddress 0 -endaddress 255 -wordsperline 1 <RED_RAM_ARRAY_PATH>
# Repeat for G and B; files are written to simulation/run_birds.
# From repo root:
# python image_tests/mem_to_image.py simulation/run_birds --format mem --noisy-image image_tests/output/Birds_256/Birds_256_noisy.png --verify
