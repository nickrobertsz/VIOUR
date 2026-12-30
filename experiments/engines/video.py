#!/usr/bin/env python3
"""Do the video engines work beside the processor, the shader cores and each other, or do they only claim to?

video.py OUT.json [rounds] [seconds per case]. Needs ffmpeg and build/copytest. Cases that this machine cannot do are
listed as impossible, with ffmpeg's own words, and are not an error: your machine is allowed to be different.
LIBVA_DRIVERS_PATH chooses another VA-API driver. The film is made here, so nobody's lawyer has to watch it.
"""
import json, os, re, signal, statistics, subprocess, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
W, H, FRAMES = 1920, 1080, 150
FIXED = ["-q:v", "36"]
FF = ["ffmpeg", "-hide_banner", "-nostdin", "-y"]
ENV = {**os.environ, "LIBVA_MESSAGING_LEVEL": "0"}


def render_node():
    """The first graphics device whose driver speaks VA-API natively. NVIDIA's does not, and says so at length."""
    for n in sorted(Path("/sys/class/drm").glob("renderD*")):
        if (n/"device/vendor").read_text().strip() in ("0x8086", "0x1002"): return f"/dev/dri/{n.name}"
    return "/dev/dri/renderD128"


def cases(d):
    raw = ["-f", "rawvideo", "-pix_fmt", "nv12", "-s", f"{W}x{H}", "-r", "60", "-stream_loop", "LOOP", "-i", f"{d}/film.nv12"]
    h264 = ["-stream_loop", "LOOP", "-i", f"{d}/film.264.mkv"]
    va = ["-init_hw_device", f"vaapi=va:{render_node()}"]
    qsv = va+["-init_hw_device", "qsv=q@va"]
    cuvid = ["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"]
    vadec = va+["-hwaccel", "vaapi", "-hwaccel_device", "va", "-hwaccel_output_format", "vaapi", "-filter_hw_device", "va"]
    # Without Intel's HuC firmware the low power encoder cannot count bits. It gets a fixed quality instead, and no blame for the size.
    rate = ["-b:v", "8M", "-maxrate", "8M", "-bufsize", "16M", "-g", "120", "-bf", "0"]
    out = ["-f", "null", "-"]
    enc = {"x264_veryfast": ([], ["-c:v", "libx264", "-preset", "veryfast"]), "x264_medium": ([], ["-c:v", "libx264", "-preset", "medium"]),
           "nvenc_h264_p1": ([], ["-c:v", "h264_nvenc", "-preset", "p1"]), "nvenc_h264_p4": ([], ["-c:v", "h264_nvenc", "-preset", "p4"]), "nvenc_hevc_p4": ([], ["-c:v", "hevc_nvenc", "-preset", "p4"]),
           "qsv_h264": (qsv, ["-c:v", "h264_qsv", "-low_power", "0", "-preset", "medium"]), "qsv_h264_lowpower": (qsv, ["-c:v", "h264_qsv", "-low_power", "1", "-preset", "medium", *FIXED]), "qsv_hevc": (qsv, ["-c:v", "hevc_qsv", "-low_power", "0", "-preset", "medium"])}
    c = {"read_only": raw+["-c", "copy"]+out}
    enc = {k: (pre, e+(["-g", "120", "-bf", "0"] if FIXED[0] in e else rate)) for k, (pre, e) in enc.items()}
    c |= {"enc_"+k: pre+raw+e+out for k, (pre, e) in enc.items()}
    c |= {"dec_cpu": h264+out, "dec_nvdec": cuvid+h264+out, "dec_vaapi": vadec+h264+out,
          "scale_cpu": h264+["-vf", "scale=1280:720:flags=bicubic"]+out, "scale_cuda": cuvid+h264+["-vf", "scale_cuda=1280:720"]+out, "scale_vaapi": vadec+h264+["-vf", "scale_vaapi=1280:720"]+out,
          "chain_nvidia": cuvid+h264+["-c:v", "h264_nvenc", "-preset", "p1"]+rate+out, "chain_intel": vadec+h264+["-c:v", "h264_vaapi"]+rate+out,
          # the frames take the bus from one chip to the other, through main memory like everybody else
          "chain_intel_to_nvidia": vadec+["-init_hw_device", "cuda=cu:0"]+h264+["-vf", "hwdownload,format=nv12", "-c:v", "h264_nvenc", "-preset", "p1"]+rate+out}
    return c, enc


def command(case, loops): return FF+["-v", "error", "-benchmark", "-stats_period", "60", "-progress", "pipe:1"]+[str(loops) if x == "LOOP" else x for x in case]


def once(case, loops):
    """One finished job: frames per second and the processor time for each frame."""
    r = subprocess.run(command(case, loops)[:3]+["-v", "info"]+command(case, loops)[6:], capture_output=True, text=True, env=ENV, timeout=180)
    b = re.search(r"bench: utime=([\d.]+)s stime=([\d.]+)s rtime=([\d.]+)s", r.stderr)
    if r.returncode or not b: raise RuntimeError(" ".join(r.stderr.strip().splitlines()[-2:])[-300:])
    u, s, wall = map(float, b.groups()); n = int(re.findall(r"^frame=\s*(\d+)", r.stdout, re.M)[-1])
    if n != FRAMES*(loops+1): raise RuntimeError(f"{n} frames instead of {FRAMES*(loops+1)}")
    return {"fps": n/wall, "cpu_ms_per_frame": 1000*(u+s)/n, "seconds": wall}


class Neighbour:
    """Something that keeps an engine busy for as long as we measure somebody else."""
    def __init__(self, kind, all_cases, d):
        self.kind, self.log = kind, None
        if kind.startswith("cuda_"):
            self.log = open(f"{d}/cuda.log", "w+"); cmd = [str(ROOT/"build/copytest"), "0", "16", kind[5:], "120"]
        else: cmd = command(all_cases[kind], -1)
        self.p = subprocess.Popen(cmd, stdout=self.log or subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=ENV)
        time.sleep(1.5)
        if self.p.poll() is not None: raise RuntimeError(f"neighbour {kind} did not live long enough to annoy anybody")
    def rate(self, a, b):
        self.log.seek(0); t = [float(x) for x in re.findall(r"^\d+\.\d+$", self.log.read(), re.M)]; n = [x for x in t if a <= x <= b]
        return (len(n)-1)/(n[-1]-n[0])
    def stop(self):
        alive = self.p.poll() is None; self.p.send_signal(signal.SIGTERM)
        try: self.p.wait(10)
        except subprocess.TimeoutExpired: self.p.kill(); self.p.wait()
        if not alive: raise RuntimeError(f"neighbour {self.kind} died during the measurement")


def quality(d, enc):
    """The same film and the same 8 Mbit/s for all. Speed is easy when nobody looks at the picture."""
    res = {}
    for k, (pre, e) in enc.items():
        f = f"{d}/{k}.mkv"; raw = ["-f", "rawvideo", "-pix_fmt", "nv12", "-s", f"{W}x{H}", "-r", "60", "-i", f"{d}/film.nv12"]
        r = subprocess.run(FF+["-v", "error"]+pre+raw+e+[f], capture_output=True, text=True, env=ENV, timeout=120)
        if r.returncode: res[k] = {"impossible": r.stderr.strip()[-200:]}; continue
        r = subprocess.run(FF+["-v", "info", "-r", "60", "-i", f]+raw+["-lavfi", "[0:v]format=yuv420p,split[a][b];[1:v]format=yuv420p,split[c][e];[a][c]psnr;[b][e]ssim", "-f", "null", "-"], capture_output=True, text=True, env=ENV, timeout=180)
        res[k] = {"psnr_db": float(re.search(r"PSNR.*average:([\d.]+)", r.stderr)[1]), "ssim": float(re.search(r"SSIM.*All:([\d.]+)", r.stderr)[1]), "mbit_s": os.path.getsize(f)*8/(FRAMES/60)/1e6}
    return res


def decoders_agree(d):
    """H.264 leaves decoders no artistic freedom: every bit has to be the same."""
    sums = {}
    for k, pre in {"cpu": [], "nvdec": ["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"], "vaapi": ["-hwaccel", "vaapi", "-hwaccel_device", render_node(), "-hwaccel_output_format", "vaapi"]}.items():
        vf = "format=nv12" if k == "cpu" else "hwdownload,format=nv12"
        r = subprocess.run(FF+["-v", "error"]+pre+["-i", f"{d}/film.264.mkv", "-vf", vf, "-f", "md5", "-"], capture_output=True, text=True, env=ENV, timeout=120)
        sums[k] = r.stdout.strip() if not r.returncode else "impossible: "+r.stderr.strip()[-200:]
    return {"md5": sums, **{k: v == sums["cpu"] for k, v in sums.items() if k != "cpu"}}


PAIRS = [("enc_nvenc_h264_p1", "cuda_math"), ("enc_nvenc_h264_p1", "cuda_mem"), ("enc_nvenc_h264_p4", "cuda_math"), ("dec_nvdec", "cuda_math"), ("dec_nvdec", "cuda_mem"), ("scale_cuda", "cuda_math"),
         ("enc_nvenc_h264_p1", "dec_nvdec"), ("dec_nvdec", "enc_nvenc_h264_p1"), ("enc_nvenc_h264_p1", "enc_nvenc_h264_p1"),
         ("enc_nvenc_h264_p1", "enc_qsv_h264_lowpower"), ("enc_qsv_h264_lowpower", "enc_nvenc_h264_p1"), ("enc_qsv_h264_lowpower", "enc_qsv_h264_lowpower"), ("enc_qsv_h264", "enc_qsv_h264"),
         ("dec_vaapi", "dec_vaapi"), ("dec_vaapi", "enc_qsv_h264_lowpower"), ("dec_vaapi", "cuda_mem"), ("enc_qsv_h264_lowpower", "cuda_mem"), ("chain_intel", "chain_nvidia"), ("chain_nvidia", "chain_intel")]


def main():
    out = Path(sys.argv[1]); rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 3; secs = float(sys.argv[3]) if len(sys.argv) > 3 else 3
    with tempfile.TemporaryDirectory(dir="/dev/shm", prefix="viour-video-") as d:
        # a slow zoom into the Mandelbrot set with a little noise. A fast one looks impressive and starves every encoder at 8 Mbit/s
        subprocess.run(FF+["-v", "error", "-f", "lavfi", "-i", f"mandelbrot=s={W}x{H}:r=60:start_scale=1.5:end_scale=1.0:end_pts=150,noise=alls=2:allf=t:all_seed=1", "-frames:v", str(FRAMES), "-pix_fmt", "nv12", "-f", "rawvideo", f"{d}/film.nv12"], check=True, timeout=300)
        subprocess.run(FF+["-v", "error", "-f", "rawvideo", "-pix_fmt", "nv12", "-s", f"{W}x{H}", "-r", "60", "-i", f"{d}/film.nv12", "-c:v", "libx264", "-preset", "medium", "-b:v", "12M", "-pix_fmt", "yuv420p", f"{d}/film.264.mkv"], check=True, timeout=300)
        all_cases, enc = cases(d); loops, bad = {}, {}
        for k, c in all_cases.items():
            try: once(c, 0); loops[k] = max(1, round(once(c, 3)["fps"]*secs/FRAMES)-1)
            except (RuntimeError, subprocess.TimeoutExpired) as e: bad[k] = str(e)
        alone, pairs = {k: [] for k in loops}, {}
        todo = [(k, None) for k in loops]+[p for p in PAIRS if p[0] in loops and (p[1] in loops or (p[1].startswith("cuda_") and "dec_nvdec" in loops))]
        cuda = {}
        for r in range(rounds):
            for kind in ("cuda_math", "cuda_mem") if "dec_nvdec" in loops else ():
                n = Neighbour(kind, all_cases, d); a = time.monotonic(); time.sleep(secs); cuda.setdefault(kind, []).append(n.rate(a, time.monotonic())); n.stop()
            for k, nb in todo[r*7 % len(todo):]+todo[:r*7 % len(todo)]:         # another order in every round
                if (ROOT/"state/STOP").exists(): sys.exit("STOP file: stopped")
                if nb is None: alone[k].append(once(all_cases[k], loops[k])); continue
                n = Neighbour(nb, all_cases, d); a = time.monotonic()
                try: x = once(all_cases[k], loops[k]); x |= {"cuda_rate": n.rate(a, time.monotonic())} if nb.startswith("cuda_") else {}
                finally: n.stop()
                pairs.setdefault(f"{k} | {nb}", []).append(x)
        med = lambda v, f: statistics.median(x[f] for x in v)
        res = {"film": f"{W}x{H}, {FRAMES} frames, made by ffmpeg (mandelbrot + noise)", "rounds": rounds, "va_driver": os.environ.get("LIBVA_DRIVERS_PATH", "installed") and ("other" if "LIBVA_DRIVERS_PATH" in os.environ else "installed"), "impossible": bad,
               "alone": {k: {f: round(med(v, f), 3) for f in v[0]} | {"fps_all": [round(x["fps"], 1) for x in v]} for k, v in alone.items()}, "cuda_alone_kernels_per_s": {k: [round(x, 2) for x in v] for k, v in cuda.items()},
               "pairs": {k: {"fps": round(med(v, "fps"), 1), "of_alone": round(med(v, "fps")/med(alone[k.split(" | ")[0]], "fps"), 3), "fps_all": [round(x["fps"], 1) for x in v]} | ({"cuda_of_alone": round(med(v, "cuda_rate")/statistics.median(cuda[k.split(" | ")[1]]), 3)} if "cuda_rate" in v[0] else {}) for k, v in pairs.items()},
               "quality": quality(d, enc), "decoders_agree": decoders_agree(d)}
    out.write_text(json.dumps(res, indent=1)+"\n"); print(json.dumps(res, indent=1))


if __name__ == "__main__": main()
