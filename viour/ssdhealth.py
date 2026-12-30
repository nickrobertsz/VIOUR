def warnings(value):
    bits = {
        0: 'spare',
        1: 'temperature',
        2: 'reliability',
        3: 'read only',
        4: 'backup power',
        5: 'memory region',
    }
    names = []
    for i in range(6):
        if value & (1 << i):
            names.append(bits[i])
    return names

def facts(log):
    read = log.get('data_units_read', 0)
    written = log.get('data_units_written', 0)
    temp = log.get('temperature', None)
    temp_c = None if temp is None else temp - 273
    hours = log.get('power_on_hours', 0)
    pct = log.get('percent_used', 0)
    written_tb = written * 512000 / 1e12
    read_tb = read * 512000 / 1e12
    written_gb_per_hour = (written * 512000 / 1e9) / hours if hours else None
    return {
        'read_tb': read_tb,
        'written_tb': written_tb,
        'celsius': temp_c,
        'hours': hours,
        'written_gb_per_hour': written_gb_per_hour,
        'wear': pct,
    }

def judge(log):
    reasons = []
    state = 'ok'
    order = {'dead': 0, 'replace': 1, 'worn': 2, 'watch': 3, 'ok': 4}
    def set_state(s):
        nonlocal state
        if order[s] < order[state]:
            state = s

    if log.get('critical_warning', 0) & 0x8:
        reasons.append('read only')
        set_state('dead')
    if log.get('media_errors', 0) > 0:
        reasons.append('media errors')
        set_state('replace')
    has_spare = 'avail_spare' in log and 'spare_thresh' in log
    if has_spare and log['avail_spare'] < log['spare_thresh']:
        reasons.append('spare used up')
        set_state('replace')
    pct = log.get('percent_used', 0)
    if pct >= 100:
        reasons.append('worn out')
        set_state('worn')
    if 80 <= pct < 100:
        reasons.append('wears out soon')
        set_state('watch')
    if log.get('critical_warning', 0) & 0x4:
        reasons.append('reliability warning')
        set_state('worn')
    if log.get('critical_comp_time', 0) > 0 or (log.get('critical_warning', 0) & 0x2):
        reasons.append('hot')
        set_state('watch')
    return {'state': state, 'reasons': reasons}

def may_test(judgement, backed_up):
    state = judgement['state']
    if state == 'dead':
        return (False, 'drive is read only')
    if not backed_up:
        return (False, 'no backup')
    return (True, '')

