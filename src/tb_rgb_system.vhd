library ieee;
use ieee.std_logic_1164.all;

entity tb_rgb_system is
end entity tb_rgb_system;

architecture sim of tb_rgb_system is
    constant clk_period : time := 20 ns;  -- DE2-115: 50 MHz
    signal clk      : std_logic := '0';
    signal rst      : std_logic := '1';
    signal start    : std_logic := '0';
    signal done     : std_logic;
    signal finished : boolean := false;
begin

    dut: entity work.rgb_system
        port map (clk => clk, rst => rst, start => start, done => done);

    clock_gen: process
    begin
        while not finished loop
            clk <= '0';
            wait for clk_period / 2;
            clk <= '1';
            wait for clk_period / 2;
        end loop;
        clk <= '0';
        wait;
    end process;

    stimulus: process
    begin
        wait for 45 ns;
        rst <= '0';

        -- Change inputs on falling edges, away from active clock edges.
        wait until falling_edge(clk);
        start <= '1';
        wait until falling_edge(clk);
        start <= '0';

        wait until done = '1' for 10 us;
        assert done = '1'
            report "TIMEOUT: filter did not assert done"
            severity failure;
        report "Filter finished; RAM contents can now be exported." severity note;

        wait for 2 * clk_period;
        finished <= true;
        wait;
    end process;
end architecture sim;
