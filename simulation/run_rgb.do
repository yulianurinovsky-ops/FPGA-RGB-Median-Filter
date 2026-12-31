# Run from the repository root in the ModelSim/Questa Transcript:
# do simulation/run_rgb.do
# Use ModelSim Intel FPGA Edition (or map its VHDL altera_mf library first).
set root [pwd]
set src [file join $root src]
set mif [file join $root image_tests output Birds_256 mif]
if {![file exists [file join $src tb_rgb_system.vhd]]} {
    error "Change directory to the FPGA-RGB-Median-Filter repository root first."
}
set simdir [file join $root simulation run_birds]
file mkdir $simdir
foreach name {ROMmemR.mif ROMmemG.mif ROMmemB.mif} {
    set source [file join $mif $name]
    if {![file exists $source]} { error "Missing MIF: $source" }
    file copy -force $source [file join $simdir $name]
}
catch {quit -sim}
cd $simdir
if {![file isdirectory work]} { vlib work }
vmap work [file join $simdir work]

# Vendor IPs must be compiled before rgb_system; the package before its users.
foreach name {Pix_conv_pack.vhd ROM_RED.vhd ROM_GREEN.vhd ROM_BLUE.vhd RAM_RED.vhd RAM_GREEN.vhd RAM_BLUE.vhd control.vhd pipe.vhd rgb_system.vhd tb_rgb_system.vhd} {
    vcom -2008 -work work [file join $src $name]
}

vsim -t ps -voptargs=+acc -L altera_mf work.tb_rgb_system
add wave -radix binary /tb_rgb_system/clk /tb_rgb_system/rst /tb_rgb_system/start /tb_rgb_system/done
add wave -radix unsigned /tb_rgb_system/uut/rom_addr_r /tb_rgb_system/uut/ram_addr_r
add wave /tb_rgb_system/uut/buff_en_r /tb_rgb_system/uut/write_en_r

# For the original 10 ns-clock TB, done is expected before 2700 ns.
# Stop before its intentional severity FAILURE assertion at the end.
run 2700 ns
puts "DONE at 2700 ns: [examine -radix binary /tb_rgb_system/done]"
puts "Memory instances (find the 256 x 2048-bit RAM_R, RAM_G and RAM_B arrays):"
mem list -r /tb_rgb_system/uut

# Once the actual memory-array paths are known, run e.g.:
# mem save -outfile RAMmemR.mem -format hex -noaddress -startaddress 0 -endaddress 255 -wordsperline 1 <RED_RAM_ARRAY_PATH>
# Repeat for G and B. All outputs are saved in simulation/run_birds.
# Do not export until DONE is 1 and ROM initialization has been verified.
