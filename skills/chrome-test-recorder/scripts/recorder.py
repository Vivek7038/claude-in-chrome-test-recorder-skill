#!/usr/bin/env python3
"""Record a browser test run with FFmpeg, cropped to the browser page, and cut it into a short video.

Standard library only. Every command prints one line of JSON ({"ok": true, ...} or {"ok": false, "error": ...})
so an agent can read results cheaply.

  recorder.py devices                                   list screens FFmpeg can capture
  recorder.py crop --geometry '<json>' [--area page]    crop box (W:H:X:Y) from the page's window geometry
  recorder.py start --out run/part-1.mov --crop W:H:X:Y [--device 2] [--fps 30] [--max-seconds 3600]
  recorder.py status --out run/part-1.mov
  recorder.py stop --out run/part-1.mov
  recorder.py frame run/part-1.mov --at 12.5 [--width 480] [--out f.png]
  recorder.py sheet video.mp4 [--cols 3 --rows 2 --width 480] [--out sheet.png]
  recorder.py finalize --out run/video.mp4 part-1.mov@0-492 part-2.mov [--speedup 20] [--max-width 0] [--crf 20]
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import time

SYSTEM = platform.system()  # Darwin | Linux | Windows
STOP_TIMEOUT_S = 20
START_SETTLE_S = 1.5


def emit(ok: bool = True, **fields) -> None:
    print(json.dumps({"ok": ok, **fields}, separators=(",", ":")))


def die(message: str, **fields) -> None:
    emit(False, error=message, **fields)
    sys.exit(1)


def need_ffmpeg() -> None:
    missing = [tool for tool in ("ffmpeg", "ffprobe") if not shutil.which(tool)]
    if missing:
        die(f"not on PATH: {', '.join(missing)}. Install FFmpeg 6+ (macOS: brew install ffmpeg).")


def probe(path: str) -> dict:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        return {"path": path, "error": result.stderr.strip()[-300:]}
    data = json.loads(result.stdout or "{}")
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    fmt = data.get("format", {})
    return {
        "path": path,
        "duration_s": round(float(fmt.get("duration", 0) or 0), 2),
        "size_mb": round(int(fmt.get("size", 0) or 0) / 1_048_576, 1),
        "width": video.get("width"),
        "height": video.get("height"),
        "fps": video.get("avg_frame_rate"),
    }


def pid_file(out: str) -> str:
    return out + ".pid"


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except (OSError, ProcessLookupError):
        return False
    return True


def read_pid(out: str) -> int | None:
    try:
        with open(pid_file(out), encoding="utf-8") as handle:
            return int(handle.read().strip())
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- devices


def cmd_devices(_: argparse.Namespace) -> None:
    need_ffmpeg()
    if SYSTEM == "Darwin":
        listing = subprocess.run(
            ["ffmpeg", "-hide_banner", "-f", "avfoundation", "-list_devices", "true", "-i", ""],
            capture_output=True, text=True,
        ).stderr
        screens = [
            {"device": int(m.group(1)), "name": m.group(2).strip()}
            for m in re.finditer(r"\[(\d+)\] (Capture screen \d+)", listing)
        ]
        emit(screens=screens, note="Pick the screen the browser is on. Capture needs Screen Recording permission for the terminal / editor.")
    elif SYSTEM == "Linux":
        emit(screens=[{"device": os.environ.get("DISPLAY", ":0.0"), "name": "X11 display"}], note="Wayland: run under XWayland or record with a portal tool.")
    elif SYSTEM == "Windows":
        emit(screens=[{"device": "desktop", "name": "Windows desktop (gdigrab)"}])
    else:
        die(f"unsupported OS: {SYSTEM}")


# ---------------------------------------------------------------- crop


def even(value: float) -> int:
    number = int(round(value))
    return number - (number % 2)


def cmd_crop(args: argparse.Namespace) -> None:
    raw = args.geometry
    if os.path.isfile(raw):
        with open(raw, encoding="utf-8") as handle:
            raw = handle.read()
    try:
        g = json.loads(raw)
    except json.JSONDecodeError as error:
        die(f"--geometry is not JSON: {error}")
    scale = args.scale or float(g.get("dpr", 1))
    # Window position relative to the screen it is on (screen.left/top are that screen's origin).
    left = float(g["screenX"]) - float(g.get("screenLeft", 0) or 0)
    top = float(g["screenY"]) - float(g.get("screenTop", 0) or 0)
    if args.area == "page":
        side = (float(g["outerWidth"]) - float(g["innerWidth"])) / 2
        x, y = left + side, top + float(g["outerHeight"]) - float(g["innerHeight"]) - side
        w, h = float(g["innerWidth"]), float(g["innerHeight"])
    else:
        x, y, w, h = left, top, float(g["outerWidth"]), float(g["outerHeight"])
    crop = f"{even(w * scale)}:{even(h * scale)}:{even(x * scale)}:{even(y * scale)}"
    emit(crop=crop, scale=scale, area=args.area,
         note="Page area hides tabs, URL bar and other windows. Re-run if the window moves or resizes.")


# ---------------------------------------------------------------- start / stop


def capture_command(args: argparse.Namespace) -> list[str]:
    w, h, x, y = (int(part) for part in args.crop.split(":"))
    fps = str(args.fps)
    base = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    tail = ["-t", str(args.max_seconds), "-pix_fmt", "yuv420p", args.out]
    if SYSTEM == "Darwin":
        encoders = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
        codec = (["-c:v", "h264_videotoolbox", "-b:v", args.bitrate] if "h264_videotoolbox" in encoders
                 else ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "18"])
        return base + ["-f", "avfoundation", "-pixel_format", "nv12", "-capture_cursor", "1", "-framerate", fps,
                       "-i", f"{args.device}:none", "-vf", f"crop={w}:{h}:{x}:{y}"] + codec + tail
    if SYSTEM == "Linux":
        display = args.device if str(args.device).startswith(":") else os.environ.get("DISPLAY", ":0.0")
        return base + ["-f", "x11grab", "-draw_mouse", "1", "-framerate", fps, "-video_size", f"{w}x{h}",
                       "-i", f"{display}+{x},{y}", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18"] + tail
    if SYSTEM == "Windows":
        return base + ["-f", "gdigrab", "-draw_mouse", "1", "-framerate", fps, "-offset_x", str(x), "-offset_y", str(y),
                       "-video_size", f"{w}x{h}", "-i", "desktop", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18"] + tail
    die(f"unsupported OS: {SYSTEM}")
    return []


def cmd_start(args: argparse.Namespace) -> None:
    need_ffmpeg()
    if not re.fullmatch(r"\d+:\d+:\d+:\d+", args.crop or ""):
        die("--crop must be W:H:X:Y (from the crop command)")
    existing = read_pid(args.out)
    if existing and alive(existing):
        die("already recording to this file", pid=existing)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    log_path = args.out + ".log"
    log = open(log_path, "w", encoding="utf-8")
    flags = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if SYSTEM == "Windows" else {"start_new_session": True}
    process = subprocess.Popen(capture_command(args), stdin=subprocess.DEVNULL, stdout=log, stderr=log, **flags)
    time.sleep(START_SETTLE_S)
    if process.poll() is not None:
        log.close()
        with open(log_path, encoding="utf-8") as handle:
            tail = handle.read()[-400:]
        die("ffmpeg exited at start (screen permission? wrong device? crop outside the screen?)", log=tail)
    with open(pid_file(args.out), "w", encoding="utf-8") as handle:
        handle.write(str(process.pid))
    emit(recording=args.out, pid=process.pid, log=log_path)


def cmd_status(args: argparse.Namespace) -> None:
    pid = read_pid(args.out)
    size = os.path.getsize(args.out) if os.path.exists(args.out) else 0
    emit(recording=bool(pid and alive(pid)), pid=pid, size_mb=round(size / 1_048_576, 1))


def cmd_stop(args: argparse.Namespace) -> None:
    pid = read_pid(args.out)
    if not pid:
        die("no pid file: not started with this --out, or already stopped")
    if alive(pid):
        os.kill(pid, signal.CTRL_BREAK_EVENT if SYSTEM == "Windows" else signal.SIGINT)
        deadline = time.time() + STOP_TIMEOUT_S
        while alive(pid) and time.time() < deadline:
            time.sleep(0.3)
        if alive(pid):
            os.kill(pid, signal.SIGTERM)
    try:
        os.remove(pid_file(args.out))
    except OSError:
        pass
    need_ffmpeg()
    emit(stopped=True, **probe(args.out))


# ---------------------------------------------------------------- frame / sheet


def cmd_frame(args: argparse.Namespace) -> None:
    need_ffmpeg()
    out = args.out or f"{os.path.splitext(args.video)[0]}-{args.at:g}s.png"
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", str(args.at), "-i", args.video,
         "-frames:v", "1", "-vf", f"scale={args.width}:-1", out],
        capture_output=True, text=True,
    )
    if result.returncode != 0 or not os.path.exists(out):
        die("could not grab a frame", detail=result.stderr[-300:])
    emit(frame=out)


def cmd_sheet(args: argparse.Namespace) -> None:
    need_ffmpeg()
    info = probe(args.video)
    duration = info.get("duration_s") or 0
    if duration <= 0:
        die("video has no duration", **info)
    count = args.cols * args.rows
    out = args.out or f"{os.path.splitext(args.video)[0]}-sheet.png"
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", args.video, "-frames:v", "1",
         "-vf", f"fps={count}/{duration},scale={args.width}:-1,tile={args.cols}x{args.rows}", out],
        capture_output=True, text=True,
    )
    if result.returncode != 0 or not os.path.exists(out):
        die("could not build the contact sheet", detail=result.stderr[-300:])
    emit(sheet=out, frames=count, every_s=round(duration / count, 1))


# ---------------------------------------------------------------- finalize


def parse_part(spec: str) -> tuple[str, float | None, float | None]:
    path, _, span = spec.partition("@")
    if not span:
        return path, None, None
    start, _, end = span.partition("-")
    return path, float(start) if start else None, float(end) if end else None


def cmd_finalize(args: argparse.Namespace) -> None:
    need_ffmpeg()
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    labels = []
    chains = []
    for index, spec in enumerate(args.parts):
        path, start, end = parse_part(spec)
        if not os.path.exists(path):
            die(f"part not found: {path}")
        if start is not None:
            cmd += ["-ss", str(start)]
        if end is not None:
            cmd += ["-to", str(end)]
        cmd += ["-i", path]
        chains.append(f"[{index}:v]setpts=PTS-STARTPTS,fps={args.fps}[v{index}]")
        labels.append(f"[v{index}]")
    graph = ";".join(chains) + ";" + "".join(labels) + f"concat=n={len(labels)}:v=1:a=0"
    if args.speedup > 0:
        # Drop frames that don't change (waits, idle screens); at most `speedup` in a row, so idle plays that much faster.
        graph += f",mpdecimate=max={args.speedup},setpts=N/{args.fps}/TB"
    if args.max_width > 0:
        graph += f",scale='min(iw,{args.max_width})':-2"
    graph += "[out]"
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    cmd += ["-filter_complex", graph, "-map", "[out]", "-r", str(args.fps), "-c:v", "libx264", "-preset", args.preset,
            "-crf", str(args.crf), "-pix_fmt", "yuv420p", "-movflags", "+faststart", args.out]
    started = time.time()
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        die("ffmpeg failed", detail=result.stderr[-500:])
    emit(video=args.out, seconds_to_encode=round(time.time() - started), **probe(args.out))


# ---------------------------------------------------------------- cli


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("devices").set_defaults(run=cmd_devices)

    crop = sub.add_parser("crop")
    crop.add_argument("--geometry", required=True, help="JSON from the geometry snippet, or a file holding it")
    crop.add_argument("--area", choices=["page", "window"], default="page")
    crop.add_argument("--scale", type=float, default=0, help="pixels per CSS px; default the page's devicePixelRatio")
    crop.set_defaults(run=cmd_crop)

    start = sub.add_parser("start")
    start.add_argument("--out", required=True)
    start.add_argument("--crop", required=True)
    start.add_argument("--device", default="2" if SYSTEM == "Darwin" else ":0.0")
    start.add_argument("--fps", type=int, default=30)
    start.add_argument("--bitrate", default="14M")
    start.add_argument("--max-seconds", type=int, default=3600)
    start.set_defaults(run=cmd_start)

    for name, handler in (("status", cmd_status), ("stop", cmd_stop)):
        command = sub.add_parser(name)
        command.add_argument("--out", required=True)
        command.set_defaults(run=handler)

    frame = sub.add_parser("frame")
    frame.add_argument("video")
    frame.add_argument("--at", type=float, required=True)
    frame.add_argument("--width", type=int, default=480)
    frame.add_argument("--out")
    frame.set_defaults(run=cmd_frame)

    sheet = sub.add_parser("sheet")
    sheet.add_argument("video")
    sheet.add_argument("--cols", type=int, default=3)
    sheet.add_argument("--rows", type=int, default=2)
    sheet.add_argument("--width", type=int, default=480)
    sheet.add_argument("--out")
    sheet.set_defaults(run=cmd_sheet)

    final = sub.add_parser("finalize")
    final.add_argument("parts", nargs="+", help="part.mov or part.mov@START-END (seconds; either side optional)")
    final.add_argument("--out", required=True)
    final.add_argument("--speedup", type=int, default=20, help="max idle frames dropped in a row; 0 keeps real time")
    final.add_argument("--fps", type=int, default=30)
    final.add_argument("--crf", type=int, default=20)
    final.add_argument("--preset", default="medium")
    final.add_argument("--max-width", type=int, default=0, help="downscale wider videos; 0 keeps full resolution")
    final.set_defaults(run=cmd_finalize)

    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
