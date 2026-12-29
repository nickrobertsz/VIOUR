import tempfile
from pathlib import Path
from viour.sensors import temperatures, cpu_temperature, cpu_mhz, energy_uj, power_w
r = Path(tempfile.mkdtemp())
def w(p, t): p = r / p; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(t)
assert temperatures(r) == {} and cpu_mhz(str(r)) == [] and energy_uj(r) == {}
w('sys/class/hwmon/hwmon0/name', 'k10temp\n'); w('sys/class/hwmon/hwmon0/temp1_input', '61500\n'); w('sys/class/hwmon/hwmon0/temp1_label', 'Tctl\n'); w('sys/class/hwmon/hwmon0/temp3_input', '50000\n'); w('sys/class/hwmon/hwmon0/temp4_input', 'x\n')
w('sys/class/hwmon/hwmon1/name', 'nvme\n'); w('sys/class/hwmon/hwmon1/temp1_input', '40000'); w('sys/class/hwmon/hwmon2/name', 'nvme\n'); w('sys/class/hwmon/hwmon2/temp1_input', '45000'); w('sys/class/hwmon/hwmon3/temp1_input', '99000')
t = temperatures(r); assert t == {'k10temp/Tctl': 61.5, 'k10temp/temp3': 50.0, 'nvme/temp1': 45.0}, t
assert cpu_temperature(t) == 61.5 and cpu_temperature({'nvme/temp1': 45.0}) is None and cpu_temperature({}) is None
for i, f in ((0, 1000000), (10, 3000000), (2, 2500000)): w(f'sys/devices/system/cpu/cpu{i}/cpufreq/scaling_cur_freq', f'{f}\n')
assert cpu_mhz(r) == [1000.0, 2500.0, 3000.0], cpu_mhz(r)
w('sys/class/powercap/intel-rapl:0/name', 'package-0\n'); w('sys/class/powercap/intel-rapl:0/energy_uj', '5000000\n'); w('sys/class/powercap/intel-rapl:0:0/name', 'core\n'); w('sys/class/powercap/intel-rapl:0:0/energy_uj', '1\n'); w('sys/class/powercap/intel-rapl/enabled', '1\n')
assert energy_uj(r) == {'package-0': 5000000}, energy_uj(r)
assert power_w({'a': 0, 'b': 9, 'c': 1}, {'a': 30000000, 'b': 1}, 2.0) == {'a': 15.0}
temperatures(); cpu_mhz(); energy_uj()
import inspect
for g in (temperatures, cpu_mhz, energy_uj): assert str(inspect.signature(g).parameters['root'].default) == '/', (g.__name__, "the default of root must be '/', otherwise the folder where the program was started is searched")
assert power_w({'a': 5}, {'a': 5}, 1) == {'a': 0.0}, 'no change is 0 watts, not a counter that ran backwards'
