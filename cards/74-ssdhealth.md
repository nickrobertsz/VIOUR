---
target: viour/ssdhealth.py
lang: python
test: tests/cards/test_ssdhealth.py
priority: 1
worker: ps4-fat
---
Judges the health report of an NVMe drive. `log` is a dict with whole numbers as `nvme smart-log -o json` prints it. A key that is missing counts as 0, except where the text says something else. No file is read and no command is started.
- `warnings(value)`: the names of the bits that are set in `critical_warning`, in the order of the bits: bit 0 'spare', bit 1 'temperature', bit 2 'reliability', bit 3 'read only', bit 4 'backup power', bit 5 'memory region'. Higher bits are ignored.
- `facts(log)`: dict with 'read_tb' and 'written_tb' (data_units_read, data_units_written; one unit is 512000 bytes; 1 TB = 1e12 bytes; not rounded), 'celsius' (temperature - 273, None when the key temperature is missing), 'hours' (power_on_hours), 'written_gb_per_hour' (written bytes / 1e9 / hours, None when hours is 0), 'wear' (percent_used).
- `judge(log)`: dict {'state': ..., 'reasons': [...]}. Go through this list from top to bottom and collect every reason that is true:
  1. 'read only': bit 3 is set -> state 'dead'
  2. 'media errors': media_errors > 0 -> 'replace'
  3. 'spare used up': avail_spare < spare_thresh (only when both keys are there) -> 'replace'
  4. 'worn out': percent_used >= 100 -> 'worn'
  5. 'wears out soon': percent_used from 80 to 99 -> 'watch'
  6. 'reliability warning': bit 2 is set -> 'worn'
  7. 'hot': critical_comp_time > 0 or bit 1 is set -> 'watch'
  The state is the worst one of the reasons that are true. From bad to good: 'dead', 'replace', 'worn', 'watch', 'ok'. No reason: 'ok'.
- `may_test(judgement, backed_up)`: may the drive be erased and tested by writing? A tuple (bool, text). State 'dead' -> (False, 'drive is read only'); otherwise not backed up -> (False, 'no backup'); otherwise (True, '').
