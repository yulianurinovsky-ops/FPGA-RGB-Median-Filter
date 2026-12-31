library ieee;
use ieee.std_logic_1164.all;

entity proj_top is
port (
      clk    : in    std_logic;
      rst    : in    std_logic;
      start  : in    std_logic;
      done   : out   std_logic);
      attribute altera_chip_pin_lc: string;
      attribute altera_chip_pin_lc of clk  : signal is "Y2";
      attribute altera_chip_pin_lc of rst  : signal is "AB28";
      attribute altera_chip_pin_lc of start: signal is "AC28";
      attribute altera_chip_pin_lc of done : signal is "E21";
end entity proj_top;

architecture arc_proj_top of proj_top is
    signal rst_sync   : std_logic_vector(1 downto 0);
    signal start_sync : std_logic_vector(1 downto 0);
begin

    -- sync the switches to the clock
    process(clk, rst)
    begin
        if rst = '1' then
            rst_sync   <= "11";
            start_sync <= "00";
        elsif rising_edge(clk) then
            rst_sync   <= rst_sync(0) & '0';
            start_sync <= start_sync(0) & start;
        end if;
    end process;

    core : entity work.rgb_system
        port map (
            clk   => clk,
            rst   => rst_sync(1),
            start => start_sync(1),
            done  => done
        );

end architecture arc_proj_top;
