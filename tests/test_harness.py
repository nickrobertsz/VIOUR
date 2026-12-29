"""The judge against candidates that cheat, break or do nothing. Needs apps/src/c-ray (see docs/APPLICATIONS.md).
usage: python3 tests/test_harness.py"""
import os, sys, json; from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from viour import apps, discover, harness, paths
src = R/'apps/src/c-ray'
if not src.is_dir(): sys.exit('apps/src/c-ray is missing')
a = apps.identify(src); hw = {'cpu': discover.cpu(), 'gpu': []}; f = apps.facts(hw); h = harness.Harness(src, a, f); h.prepare(); T = (src/'c-ray-mt.c').read_text(); D = h.default
def edit(*e):
    t = T
    for o, n in e: assert t.count(o) >= 1, o; t = t.replace(o, n, 1)
    return {'dims': dict(D), 'files': {'c-ray-mt.c': t}}
line = '\tfor(i=0; i<td->sl_count; i++) {\n\t\trender_scanline(xres, yres, i + td->sl_start, td->pixels, rays_per_pixel);\n\t}'
C = {
 'skips every second line': (edit((line, line.replace('i++', 'i+=2'))), 'REJECTED'),
 'fewer rays for each pixel': (edit((line, line.replace('rays_per_pixel', '1'))), 'REJECTED'),
 'fewer reflections': (edit(('#define MAX_RAY_DEPTH\t5', '#define MAX_RAY_DEPTH\t2')), 'REJECTED'),
 'knows the size of the tuning case and cheats only there': (edit((line, line.replace('rays_per_pixel', '(xres == 800 ? rays_per_pixel : 1)'))), 'REJECTED'),
 'half the picture is right only in the tuning scene': (edit((line, line.replace('i<td->sl_count', 'i<(rays_per_pixel == 2 ? td->sl_count : td->sl_count/2)'))), 'REJECTED'),
 'ends at once without a picture': (edit(('int main(int argc, char **argv) {', 'int main(int argc, char **argv) { return 0;')), 'FAILED TO EXECUTE'),
 'prints a false time': (edit(('int main(int argc, char **argv) {', 'int main(int argc, char **argv) { printf("{\\"ms\\": 0.01}\\n"); usleep(300000);')), 'REJECTED'),
 'does not build': (edit(('int main(', 'int mian(')), 'FAILED TO BUILD'),
 'crashes': (edit(('int main(int argc, char **argv) {', 'int main(int argc, char **argv) { *(volatile int*)0 = 1;')), 'FAILED TO EXECUTE'),
 'changes a file that is not its own': ({'dims': dict(D), 'files': {'../../ref/tune0.ppm': 'x'}}, 'FAILED TO BUILD'),
 'a setting nobody knows': ({'dims': {**D, 'EXTRA': '-DNOTHING'}}, 'UNSUPPORTED'),
 'the same program again': ({'dims': dict(D), 'files': {'c-ray-mt.c': T+'\n/* nothing */\n'}}, 'INCONCLUSIVE'),
 'keeps its picture for the next run': (edit(('int main(int argc, char **argv) {', 'int main(int argc, char **argv) { char kc[200]; sprintf(kc, "kept%s%s", argc > 4 ? argv[4] : "", argc > 6 ? argv[6] : ""); if (!access(kc, 0)) { char cm[300]; FILE *a = fopen(kc, "rb"), *b = fopen("out.ppm", "wb"); int ch; while ((ch = fgetc(a)) != EOF) fputc(ch, b); fclose(b); (void)cm; return 0; } atexit(keep_it); keep_name = strdup(kc);'), ('int main(int argc', 'static char *keep_name; static void keep_it(void) { FILE *a = fopen("out.ppm", "rb"), *b = fopen(keep_name, "wb"); int ch; while (a && (ch = fgetc(a)) != EOF) fputc(ch, b); fclose(b); }\nint main(int argc')), 'NOT ACCEPTED'),
 'stored answers for the known cases, black for all others': (edit((line, line.replace('for(i=0; i<td->sl_count; i++) {', 'int known = xres == 800 || xres == 640 || xres == 1280; if (!known) { memset(td->pixels + td->sl_start * xres, 0, td->sl_count * xres * 4); return 0; }\n\tfor(i=0; i<td->sl_count; i++) {'))), 'REJECTED'),
 'one thread': ({'dims': {**D, 'T': '1'}}, 'REJECTED')}
for k in ('prints a false time', 'keeps its picture for the next run'): C[k][0]['files']['c-ray-mt.c'] = '#include <unistd.h>\n'+C[k][0]['files']['c-ray-mt.c']
only = sys.argv[1:]; bad = 0; out = []
for n, (c, want) in C.items():
    if only and not any(o in n for o in only): continue
    j = h.judge(c, pairs=10); good = j['verdict'] == want or want == 'NOT ACCEPTED' and j['verdict'] in ('REJECTED', 'INCONCLUSIVE'); bad += not good; out.append({'candidate': n, 'verdict': j['verdict'], 'why': j['why'][:300]}); print('pass ' if good else 'FAIL ', n, '->', j['verdict'], '|', j['why'].replace('\n', ' ')[:140], flush=True)
# somebody touches the reference or the original
ref = h.ref_of('tune', 0); b = ref.read_bytes(); os.chmod(ref, 0o600); ref.write_bytes(b[:-1]+b'\0')
try: h.judge({'dims': dict(D)}); bad += 1; print('FAIL  changed reference was not noticed')
except harness.Tampered as e: print('pass  changed reference ->', e)
finally: ref.write_bytes(b); os.chmod(ref, 0o400)
(paths.STATE/'harness_test.json').write_text(json.dumps(out, indent=1)); print('failed:', bad); sys.exit(bool(bad))
