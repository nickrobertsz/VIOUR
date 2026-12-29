---
target: viour/sensors.py
lang: python
test: tests/cards/test_sensors.py
---
Reads temperatures, clocks and energy from Linux system files, on Intel, AMD and ARM machines. `root` is the folder that contains `sys` (default `'/'`), so that tests can use their own. Use pathlib. A file that is missing or unreadable (OSError, ValueError) is skipped, never an error.
- `temperatures(root='/')`: dict name -> degrees Celsius (float). For every folder `sys/class/hwmon/hwmon*`: read the file `name`; for every `temp*_input` in it the value is the number / 1000; the label is the content of the matching `temp*_label` when it exists, else the part before `_input` (`temp1`). The key is `name/label`. When a key exists already, keep the larger value.
- `cpu_temperature(temps)`: from such a dict the largest value whose name (before the first '/') is one of 'coretemp', 'k10temp', 'zenpower', 'cpu_thermal'; None when there is none.
- `cpu_mhz(root='/')`: list of floats, the content of `sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq` / 1000, ordered by the number of the CPU (cpu2 before cpu10).
- `energy_uj(root='/')`: dict name -> int for each folder `sys/class/powercap/*` that has the files `name` and `energy_uj` and whose folder name contains exactly one ':'.
- `power_w(e0, e1, seconds)`: dict name -> watts for the names in both dicts: (e1 - e0) / 1e6 / seconds; names whose counter ran backwards (e1 < e0) are left out.
All texts are read with strip().
