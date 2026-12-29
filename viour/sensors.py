import pathlib


def temperatures(root='/'):

    root = pathlib.Path(root)
    out = {}
    hwmon_dir = root / 'sys' / 'class' / 'hwmon'
    for hwmon in sorted(hwmon_dir.glob('hwmon*')):
        try:
            name = (hwmon / 'name').read_text().strip()
        except (OSError, ValueError):
            continue
        for temp in sorted(hwmon.glob('temp*_input')):
            try:
                deg = float(temp.read_text().strip()) / 1000.0
            except (OSError, ValueError):
                continue
            label_file = temp.parent / (temp.name[:-len('_input')] + '_label')
            try:
                label = label_file.read_text().strip()
            except (OSError, ValueError):
                label = temp.name[:-len('_input')]
            key = f'{name}/{label}'
            if key not in out or out[key] < deg:
                out[key] = deg
    return out


def cpu_temperature(temps):

    best = None
    for name, deg in temps.items():
        if name.split('/')[0] in ('coretemp', 'k10temp', 'zenpower', 'cpu_thermal'):
            if best is None or deg > best:
                best = deg
    return best


def cpu_mhz(root='/'):

    root = pathlib.Path(root)
    out = []
    cpu_dir = root / 'sys' / 'devices' / 'system' / 'cpu'
    for p in sorted(cpu_dir.glob('cpu[0-9]*'), key=lambda p: int(p.name[3:]) if p.name[3:].isdigit() else -1):
        if not p.name[3:].isdigit():
            continue
        try:
            freq = float((p / 'cpufreq' / 'scaling_cur_freq').read_text().strip()) / 1000.0
        except (OSError, ValueError):
            continue
        out.append(freq)
    return out


def energy_uj(root='/'):

    root = pathlib.Path(root)
    out = {}
    for p in sorted((root / 'sys' / 'class' / 'powercap').glob('*')):
        if p.name.count(':') != 1:
            continue
        try:
            name = (p / 'name').read_text().strip()
            energy = int((p / 'energy_uj').read_text().strip())
        except (OSError, ValueError):
            continue
        out[name] = energy
    return out


def power_w(e0, e1, seconds):

    out = {}
    for name in e0:
        if name in e1 and e1[name] >= e0[name]:
            out[name] = (e1[name] - e0[name]) / 1e6 / seconds
    return out

