from viour.fingerprint import SECTIONS, digest, changes, stale, expired
a = {'cpu.model': 'X', 'gpu.0.driver': '1', 'gpu.0.uuid': 'u', 'ram.mb': '16000', 'storage.device': 'd', 'power.source': 'ac', 'os.kernel': '7', 'bench.version': '1', 'display.owner': 'gpu0'}
assert digest(a) == digest(dict(reversed(list(a.items())))) and len(digest(a)) == 64 and digest(a) != digest({**a, 'cpu.model': 'Y'})
import hashlib; assert digest({'b': '1', 'a': '2'}) == hashlib.sha256(b'{"a":"2","b":"1"}').hexdigest()
assert changes(a, a) == [] and stale(a, a) == {}
b = {**a, 'gpu.0.driver': '2'}; assert changes(a, b) == [('gpu.0.driver', '1', '2')]; assert set(stale(a, b)) == {'gpu', 'if', 'dual', 'memory'} and stale(a, b)['gpu'] == ['gpu.0.driver'], stale(a, b)
b = {**a, 'gpu.1.uuid': 'n'}; del b['storage.device']; assert changes(a, b) == [('gpu.1.uuid', None, 'n'), ('storage.device', 'd', None)], changes(a, b); assert 'storage' in stale(a, b)
assert set(stale(a, {**a, 'display.owner': 'gpu1'})) == {'dual'}; assert set(stale(a, {**a, 'bench.version': '2'})) == set(SECTIONS)
assert expired(0, 31 * 86400) and not expired(0, 30 * 86400) and expired(0, 2 * 86400, 1)
