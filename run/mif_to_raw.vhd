library ieee;
use ieee.std_logic_1164.all;
use std.textio.all;
--------------------------------
entity mif_to_raw is
   generic
      (file_path  : string := "output_files/";
       red_file   : string := "red.mif";
       green_file : string := "green.mif";
       blue_file  : string := "blue.mif";
       raw_file   : string := "result.raw";
       bmp_file   : string := "result.bmp";
       -- noisy input image, for the comparison picture
       rom_path   : string := "./";
       comp_file  : string := "compare.bmp";
       -- RAM pixel 0 occupies bits 7:0; exported words are MSB first.
       ram_lsb_first : boolean := true);
end entity mif_to_raw;
-------------------------------
architecture arc_mif_to_raw of mif_to_raw is
   constant pic_width  : integer := 256;
   constant pic_height : integer := 256;
   type byte_file is file of character;
   type row_arr   is array (0 to pic_width-1) of integer range 0 to 255;
   type color_arr is array (0 to pic_height-1) of row_arr;

   -- value of one digit, -1 if it is not a digit
   function digit(c : character) return integer is
   begin
      case c is
         when '0' to '9' => return character'pos(c) - character'pos('0');
         when 'A' to 'F' => return character'pos(c) - character'pos('A') + 10;
         when 'a' to 'f' => return character'pos(c) - character'pos('a') + 10;
         when others     => return -1;
      end case;
   end function digit;

   function has(s, key : string) return boolean is
   begin
      for i in integer range 1 to s'length - key'length + 1 loop
         if s(i to i + key'length - 1) = key then
            return true;
         end if;
      end loop;
      return false;
   end function has;

   procedure read_mif(name : in string; pic : out color_arr;
                      lsb_first : in boolean := false) is
      file mif_source       : text;
      variable status       : file_open_status;
      variable l            : line;
      variable addr_base    : integer := 10;
      variable data_base    : integer := 16;
      variable digits       : integer := 2;   -- digits in one pixel
      variable first, last  : integer;
      variable pos, value   : integer;
      variable rows         : integer := 0;
      variable row          : row_arr;
      type seen_arr is array (0 to pic_height-1) of boolean;
      variable seen : seen_arr := (others => false);
   begin
      file_open(status, mif_source, name, read_mode);
      assert (status = open_ok)
         report "can not open " & name
      severity failure;
      while not endfile(mif_source) loop
         readline(mif_source, l);
         if has(l.all, "ADDRESS_RADIX") then
            if    has(l.all, "HEX") then addr_base := 16;
            elsif has(l.all, "BIN") then addr_base := 2;
            end if;
         elsif has(l.all, "DATA_RADIX") then
            assert has(l.all, "HEX") or has(l.all, "BIN")
               report "data radix must be HEX or BIN in " & name
            severity failure;
            if has(l.all, "BIN") then
               data_base := 2;
               digits    := 8;
            end if;
         elsif has(l.all, ":") and not has(l.all, "--") then
            -- address: "5" or "[5..9]"
            first := 0;
            last  := -1;
            pos   := 1;
            while l(pos) /= ':' loop
               if l(pos) = '.' and last < 0 then
                  last := 0;
               elsif digit(l(pos)) >= 0 and last < 0 then
                  first := first * addr_base + digit(l(pos));
               elsif digit(l(pos)) >= 0 then
                  last := last * addr_base + digit(l(pos));
               end if;
               pos := pos + 1;
            end loop;
            if last < 0 then
               last := first;
            end if;
            assert (first >= 0 and last < pic_height and first <= last)
               report "invalid address range in " & name severity failure;
            -- ROM pixel 0 is in the MSBs; RAM pixel 0 is in the LSBs.
            while digit(l(pos)) < 0 loop
               pos := pos + 1;
            end loop;
            for i in row'range loop
               value := 0;
               for d in 1 to digits loop
                  assert digit(l(pos)) >= 0 and digit(l(pos)) < data_base
                     report "short data word in " & name
                  severity failure;
                  value := value * data_base + digit(l(pos));
                  pos   := pos + 1;
               end loop;
               if lsb_first then
                  row(row'high-i) := value;
               else
                  row(i) := value;
               end if;
            end loop;
            for i in first to last loop
               assert not seen(i) report "duplicate memory address in " & name severity failure;
               seen(i) := true;
               pic(i) := row;
               rows   := rows + 1;
            end loop;
         end if;
      end loop;
      file_close(mif_source);
      assert (rows = pic_height)
         report name & " has " & integer'image(rows) & " rows"
      severity failure;
      report name & " OK";
   end procedure read_mif;
begin
   process is
      file raw_destination : byte_file;
      file bmp_destination : byte_file;
      constant gap : integer := 8;   -- white columns between the pictures
      variable pic_r, pic_g, pic_b : color_arr;
      variable rom_r, rom_g, rom_b : color_arr;

      procedure write_int(n, bytes : in integer) is
         variable temp : integer := n;
      begin
         for i in 1 to bytes loop
            write(bmp_destination, character'val(temp mod 256));
            temp := temp / 256;
         end loop;
      end procedure write_int;

      procedure write_header(width : in integer) is
      begin
         write(bmp_destination, 'B');
         write(bmp_destination, 'M');
         write_int(54 + width * pic_height * 3, 4);
         write_int(0, 4);
         write_int(54, 4);
         write_int(40, 4);
         write_int(width, 4);
         write_int(pic_height, 4);
         write_int(1, 2);
         write_int(24, 2);
         write_int(0, 4);
         write_int(width * pic_height * 3, 4);
         write_int(0, 16);
      end procedure write_header;

      procedure write_pixel(r, g, b : in integer) is
      begin
         write(bmp_destination, character'val(b));
         write(bmp_destination, character'val(g));
         write(bmp_destination, character'val(r));
      end procedure write_pixel;
   begin
      read_mif(file_path & red_file,   pic_r, ram_lsb_first);
      read_mif(file_path & green_file, pic_g, ram_lsb_first);
      read_mif(file_path & blue_file,  pic_b, ram_lsb_first);

      file_open(raw_destination, file_path & raw_file, write_mode);
      for i in 0 to pic_height-1 loop
         for j in 0 to pic_width-1 loop
            write(raw_destination, character'val(pic_r(i)(j)));
            write(raw_destination, character'val(pic_g(i)(j)));
            write(raw_destination, character'val(pic_b(i)(j)));
         end loop;
      end loop;
      file_close(raw_destination);

      -- BMP copy, only for viewing in Windows
      file_open(bmp_destination, file_path & bmp_file, write_mode);
      write_header(pic_width);
      for i in pic_height-1 downto 0 loop
         for j in 0 to pic_width-1 loop
            write_pixel(pic_r(i)(j), pic_g(i)(j), pic_b(i)(j));
         end loop;
      end loop;
      file_close(bmp_destination);

      -- noisy input on the left, result on the right
      read_mif(rom_path & "ROMmemR.mif", rom_r);
      read_mif(rom_path & "ROMmemG.mif", rom_g);
      read_mif(rom_path & "ROMmemB.mif", rom_b);
      file_open(bmp_destination, file_path & comp_file, write_mode);
      write_header(2 * pic_width + gap);
      for i in pic_height-1 downto 0 loop
         for j in 0 to pic_width-1 loop
            write_pixel(rom_r(i)(j), rom_g(i)(j), rom_b(i)(j));
         end loop;
         for j in 1 to gap loop
            write_pixel(255, 255, 255);
         end loop;
         for j in 0 to pic_width-1 loop
            write_pixel(pic_r(i)(j), pic_g(i)(j), pic_b(i)(j));
         end loop;
      end loop;
      file_close(bmp_destination);
      report "result files created";
      wait;
   end process;
end architecture arc_mif_to_raw;
