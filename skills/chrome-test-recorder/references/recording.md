# Recording

## Geometry

Run in the tab with `javascript_tool` and pass the result to `recorder.py crop --geometry '<json>'`:

```js
JSON.stringify({screenX, screenY, outerWidth, outerHeight, innerWidth, innerHeight,
  dpr: devicePixelRatio, screenLeft: screen.left ?? screen.availLeft ?? 0, screenTop: screen.top ?? 0})
```

Re-measure whenever the window moves or resizes, the zoom changes, or you start a new part.

## Crop maths

- `screenX/screenY` are global; `screen.left/top` are the origin of the screen the window is on. Their difference is
  the window's position on its own screen.
- Page area = window minus browser UI: `top + (outerHeight - innerHeight)`, width `innerWidth`, height `innerHeight`.
  It also hides "Claude is debugging this browser" style info bars, tabs and the URL bar.
- Multiply by `devicePixelRatio` (macOS Retina = 2). FFmpeg captures a screen at its native pixels.
- W, H, X, Y are rounded down to even numbers (H.264 needs even sizes).
- Page overlays drawn by the extension itself (a small "working" badge) can't be cropped out.

## Devices

| OS | Input | Device | Notes |
|---|---|---|---|
| macOS | `avfoundation` | `Capture screen N` index from `devices` (often 2 on a laptop: 0–1 are cameras) | Terminal / editor needs Screen Recording permission (System Settings → Privacy & Security). The first capture may show a prompt; the user clicks Allow. |
| Linux | `x11grab` | `$DISPLAY` | Wayland: run the browser under XWayland. |
| Windows | `gdigrab` | `desktop` | Best effort; stop uses CTRL_BREAK. |

## Encoders

- Capture (live): macOS `h264_videotoolbox` at 14 Mb/s (low CPU); others `libx264 -preset ultrafast -crf 18`.
  Raw parts are big (~300 MB per 10 minutes at Retina size); that's fine, they're kept for re-cuts.
- Final: `libx264 -preset medium -crf 20`, `+faststart`, 30 fps, full resolution unless `--max-width`.
- macOS capture only delivers frames when the screen changes, so a raw part can be shorter than wall time. Cut points
  are read from the file (`frame --at`), never from the clock.

## finalize

```
recorder.py finalize --out run/flow.mp4 run/part-1.mov@0-492 run/part-2.mov --speedup 20
```

- `part@START-END` trims each part (seconds, either side optional). Parts are joined in order.
- `--speedup N` uses `mpdecimate`: frames identical to the last kept one are dropped, at most N in a row, so waits play
  up to N× faster and real interaction stays at normal speed. `0` keeps real time.
- `--max-width 1920` for a smaller file to share in chat tools.

## Checking the result cheaply

- `recorder.py sheet video.mp4` → one 3×2 PNG of the whole video. View it once.
- `recorder.py frame video.mp4 --at 63` → one small PNG, for cut points or a single doubt.
