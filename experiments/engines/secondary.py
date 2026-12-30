#!/usr/bin/env python3
"""What does a background task cost the main work, depending on which chip has to do it? secondary.py OUT.json [rounds] [seconds]
Main work: a game-like scene and a CUDA kernel on the big graphics chip, arithmetic on all processor threads.
Background: a 1080p60 video that is decoded and encoded again, a small second 3D scene (15 frames twice a second), a neural network layer 40 times a second.
Background work keeps its pace; one that cannot is reported as too slow, because losing the race is also a way of being cheap.
Needs build/viour-bench, build/copytest, build/probe, ffmpeg; for the network build/gnatest and the GNA driver. What is missing is left out."""
import json, os, re, shutil, signal, statistics, subprocess, sys, tempfile, threading, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; B = ROOT/"build"; sys.path.insert(0, str(Path(__file__).parent)); import video
OUT = Path(sys.argv[1]); ROUNDS = int(sys.argv[2]) if len(sys.argv) > 2 else 4; SECS = float(sys.argv[3]) if len(sys.argv) > 3 else 3
ENV = {**os.environ, "LIBVA_MESSAGING_LEVEL": "0"}


class Bench:
    def __init__(s): s.p = subprocess.Popen([str(B/"viour-bench")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    def ask(s, **q): s.p.stdin.write(json.dumps(q)+"\n"); s.p.stdin.flush(); return json.loads(s.p.stdout.readline())
    def close(s): s.p.stdin.close(); s.p.wait(10)


info = Bench(); dev = [d for d in info.ask(op="info")["devices"] if d.get("usable") and d["type"] != "cpu"]; info.close()
big = next((d["uuid"] for d in dev if d["type"] == "discrete"), None); small = next((d["uuid"] for d in dev if d["type"] == "integrated"), None)
main_gpu = big or small or sys.exit("no usable graphics device"); nvidia = shutil.which("nvidia-smi") and subprocess.run(["nvidia-smi", "-L"], capture_output=True).returncode == 0
gna = next((f"/dev/dri/{n.name}" for n in Path("/sys/class/drm").glob("renderD*") if (n/"device/driver").resolve().name == "gna"), None)


class Main:
    """Speed of the main work in a window of SECS, as frames, kernels or loops per second."""
    def __init__(s): s.b = Bench(); [s.b.ask(op="scene", device=main_gpu, frames=60) for _ in range(3)]
    def game(s):
        r = [s.b.ask(op="scene", device=main_gpu, frames=int(SECS*130)) for _ in range(2)]; return {"speed": 1000/statistics.median(x["ms"] for x in r), "p99_ms": statistics.median(x["p99_ms"] for x in r)}
    def cuda(s):
        r = subprocess.run([str(B/"copytest"), "0", "16", "math", str(SECS)], capture_output=True, text=True, check=True).stdout; t = [float(x) for x in re.findall(r"^\d+\.\d+$", r, re.M)]; return {"speed": (len(t)-1)/(t[-1]-t[0])}
    def cpu(s):
        x = json.loads(subprocess.run([str(B/"probe"), "load", str(os.cpu_count()), str(round(SECS))], capture_output=True, text=True, check=True).stdout); return {"speed": x["steps"]/x["seconds"]}


class Task:
    def __init__(s, kind, d):
        s.p = None; s.kind = kind; s.stopped = False; s.n = 0; s.t0 = time.monotonic(); what, _, on = kind.partition("@")
        if what == "video":
            va = ["-init_hw_device", f"vaapi=va:{video.render_node()}"]; pre, enc = {"cpu": ([], ["-c:v", "libx264", "-preset", "veryfast"]), "big": (["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"], ["-c:v", "h264_nvenc", "-preset", "p4"]), "small": (va+["-hwaccel", "vaapi", "-hwaccel_device", "va", "-hwaccel_output_format", "vaapi"], ["-c:v", "h264_vaapi"])}[on]
            s.log = open(f"{d}/progress", "w+"); s.p = subprocess.Popen(video.FF+["-v", "error", "-progress", "pipe:1", "-stats_period", "0.5"]+pre+["-re", "-stream_loop", "-1", "-i", f"{d}/film.264.mkv"]+enc+["-b:v", "8M", "-f", "null", "-"], stdout=s.log, stderr=subprocess.DEVNULL, env=ENV)
        elif what == "net":
            s.p = subprocess.Popen([str(B/"gnatest"), gna, "affine", "1536", "8192", "100000", "bits=8", "groups=8", "check=0", "rate=40", f"on={on}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif what == "scene":
            s.b = Bench(); s.b.ask(op="scene", device={"big": big, "small": small}[on], frames=15); s.t0 = time.monotonic()
            def loop():
                while not s.stopped:
                    w = s.t0+s.n*.5-time.monotonic()
                    if w > 0: time.sleep(w)
                    s.b.ask(op="scene", device={"big": big, "small": small}[on], frames=15); s.n += 1
            s.th = threading.Thread(target=loop); s.th.start()
        time.sleep(1.2)
    def stop(s):
        """How much of its pace it kept, None when it is not known."""
        pace = None
        if s.kind.startswith("scene"): dt = time.monotonic()-s.t0; pace = s.n/(dt/.5); s.stopped = True; s.th.join(); s.b.close()
        if s.p:
            if s.p.poll() is not None: raise RuntimeError(f"{s.kind} died")
            s.p.send_signal(signal.SIGTERM)
            try: s.p.wait(10)
            except subprocess.TimeoutExpired: s.p.kill(); s.p.wait()
            if s.kind.startswith("video"): s.log.seek(0); f = re.findall(r"^fps=\s*([\d.]+)", s.log.read(), re.M); pace = float(f[-1])/60 if f else None
        return pace


def main():
    # An APU has no "big" chip, a desktop may have no "small" one. Both are complete computers and get measured like one.
    va = subprocess.run(video.FF+["-v", "error", "-vaapi_device", video.render_node(), "-f", "lavfi", "-i", "testsrc2=s=640x480:d=0.1", "-vf", "format=nv12,hwupload", "-c:v", "h264_vaapi", "-f", "null", "-"], capture_output=True, env=ENV).returncode == 0
    tasks = ["none", "video@cpu"]+["video@big"]*bool(big and nvidia)+["video@small"]*bool(small and va)+["scene@big"]*bool(big)+["scene@small"]*bool(small)+(["net@cpu", "net@gna"] if gna and (B/"gnatest").exists() else [])
    mains = ["game"]+["cuda"]*bool(nvidia and (B/"copytest").exists())+["cpu"]*(B/"probe").exists()
    with tempfile.TemporaryDirectory(dir="/dev/shm", prefix="viour-second-") as d:
        subprocess.run(video.FF+["-v", "error", "-f", "lavfi", "-i", "mandelbrot=s=1920x1080:r=60:start_scale=1.5:end_scale=1.0:end_pts=150,noise=alls=2:allf=t:all_seed=1", "-frames:v", "150", "-c:v", "libx264", "-preset", "medium", "-b:v", "12M", "-pix_fmt", "yuv420p", f"{d}/film.264.mkv"], check=True)
        m = Main(); runs = []
        for r in range(ROUNDS):
            for w in mains:
                for k in tasks[r*3 % len(tasks):]+tasks[:r*3 % len(tasks)]:
                    if (ROOT/"state/STOP").exists(): sys.exit("STOP file: stopped")
                    t = Task(k, d) if k != "none" else time.sleep(1.2)
                    try: x = getattr(m, w)()
                    finally: pace = t.stop() if t else None
                    runs.append({"round": r, "main": w, "task": k, **{a: round(b, 4) for a, b in x.items()}, "pace": pace and round(pace, 3)}); print(json.dumps(runs[-1]), flush=True)
        m.b.close()
    res = {}
    for w in mains:
        base = {x["round"]: x for x in runs if x["main"] == w and x["task"] == "none"}
        for k in tasks[1:]:
            v = [x for x in runs if x["main"] == w and x["task"] == k]; q = [x["speed"]/base[x["round"]]["speed"] for x in v]; e = {"keeps": round(statistics.median(q), 3), "each_round": [round(x, 3) for x in q], "pace": v[0]["pace"] and round(statistics.median(x["pace"] for x in v if x["pace"]), 2)}
            if w == "game": e["p99_ms"] = [round(statistics.median(x["p99_ms"] for x in base.values()), 2), round(statistics.median(x["p99_ms"] for x in v), 2)]
            res[f"{w} | {k}"] = e
    OUT.write_text(json.dumps({"rounds": ROUNDS, "seconds": SECS, "result": res, "runs": runs}, indent=1)+"\n")
    for k, v in res.items(): print("RESULT", k, v)


if __name__ == "__main__": main()
