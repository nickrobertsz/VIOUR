"""Is this NVMe drive worth keeping? Reads only: the drive is opened O_RDONLY and no command that writes, erases or tests by itself is in this file.
sudo python3 -B experiments/drive/doctor.py /dev/nvme0n1 [--share 0.01] [--seconds 300]

Worn flash cannot be repaired by software. What software can do: find out how bad it is, read what is left, and after a backup erase everything and write it full once to see whether the drive keeps its promises. That last part is not here on purpose: it needs the owner, a backup and a second pair of eyes."""
import argparse, json, mmap, os, re, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from viour import ssdhealth, surface
BLOCK = 1 << 20
def main():
    p = argparse.ArgumentParser(); p.add_argument('device'); p.add_argument('--share', type=float, default=.01); p.add_argument('--seconds', type=float, default=300); a = p.parse_args()
    if not re.fullmatch(r'/dev/nvme\d+n\d+', a.device): p.error('a whole NVMe drive, for example /dev/nvme0n1')
    log = json.loads(subprocess.run(['nvme', 'smart-log', a.device, '-o', 'json'], check=True, capture_output=True, text=True, timeout=30).stdout); j = ssdhealth.judge(log); o = {'facts': ssdhealth.facts(log), 'judgement': j}
    fd = os.open(a.device, os.O_RDONLY | os.O_DIRECT | os.O_CLOEXEC); size = os.lseek(fd, 0, os.SEEK_END); m = mmap.mmap(-1, BLOCK); s = []; end = time.monotonic()+a.seconds; todo = surface.plan(size, BLOCK, a.share)
    for at in todo:
        if time.monotonic() > end: break
        t = time.monotonic()
        try: ok = os.preadv(fd, [m], at) == BLOCK
        except OSError: ok = False      # the block is gone. The scan goes on, unlike the data
        s.append((at, (time.monotonic()-t)*1000, ok))
    o['scan'] = {**surface.summary(s, BLOCK, size//max(1, len(todo))*2), 'planned': len(todo), 'read_gb': len(s)*BLOCK/1e9, 'share_of_drive': len(s)*BLOCK/size}; o['erase_test_allowed'] = ssdhealth.may_test(j, False); print(json.dumps(o, indent=1))
if __name__ == '__main__': main()
