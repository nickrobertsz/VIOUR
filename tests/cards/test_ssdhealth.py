from viour.ssdhealth import warnings, facts, judge, may_test
OLD = {'critical_warning': 4, 'temperature': 307, 'avail_spare': 100, 'spare_thresh': 10, 'percent_used': 216, 'data_units_read': 45770370, 'data_units_written': 2616262983, 'power_on_hours': 29205, 'media_errors': 0, 'critical_comp_time': 0}
def near(a, b): return abs(a-b) < 1e-9*(1+abs(b))
def test_warnings(): assert warnings(0) == [] and warnings(4) == ['reliability'] and warnings(63) == ['spare', 'temperature', 'reliability', 'read only', 'backup power', 'memory region'] and warnings(64) == [] and warnings(9) == ['spare', 'read only']
def test_facts():
    f = facts(OLD); assert near(f['written_tb'], 1339.526647296) and near(f['read_tb'], 23.43442944) and f['celsius'] == 34 and f['hours'] == 29205 and near(f['written_gb_per_hour'], 1339526.647296/29205) and f['wear'] == 216, f
    assert facts({}) == {'read_tb': 0, 'written_tb': 0, 'celsius': None, 'hours': 0, 'written_gb_per_hour': None, 'wear': 0}
def test_judge():
    assert judge(OLD) == {'state': 'worn', 'reasons': ['worn out', 'reliability warning']}, judge(OLD)
    assert judge({}) == {'state': 'ok', 'reasons': []} and judge({'percent_used': 80}) == {'state': 'watch', 'reasons': ['wears out soon']} and judge({'percent_used': 79})['state'] == 'ok' and judge({'percent_used': 99})['state'] == 'watch' and judge({'percent_used': 100}) == {'state': 'worn', 'reasons': ['worn out']}
    assert judge({'avail_spare': 5, 'spare_thresh': 10}) == {'state': 'replace', 'reasons': ['spare used up']} and judge({'avail_spare': 10, 'spare_thresh': 10})['state'] == 'ok' and judge({'spare_thresh': 10})['state'] == 'ok' and judge({'avail_spare': 0, 'spare_thresh': 10})['state'] == 'replace'
    assert judge({'critical_warning': 2}) == judge({'critical_comp_time': 1}) == {'state': 'watch', 'reasons': ['hot']} and judge({'critical_warning': 14, 'media_errors': 2, 'percent_used': 90}) == {'state': 'dead', 'reasons': ['read only', 'media errors', 'wears out soon', 'reliability warning', 'hot']}
def test_may(): assert may_test(judge(OLD), False) == (False, 'no backup') and may_test(judge(OLD), True) == (True, '') and may_test(judge({'critical_warning': 8}), True) == (False, 'drive is read only')
