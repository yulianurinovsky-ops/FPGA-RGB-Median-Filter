create_clock -name clk -period 20.000 [get_ports clk]
derive_clock_uncertainty

# Asynchronous switches and LED
set_false_path -from [get_ports {rst start}]
set_false_path -to [get_ports done]

# JTAG clock, present only when the memory editor logic is compiled in
if {[get_collection_size [get_ports -nowarn altera_reserved_tck]] > 0} {
    create_clock -name altera_reserved_tck -period 100.000 [get_ports altera_reserved_tck]
    set_clock_groups -asynchronous -group {clk} -group {altera_reserved_tck}
}
