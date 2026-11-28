# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `start` fails at once, log mentions permission / "not authorized" | No Screen Recording permission | User grants it to the terminal / editor in OS settings, restarts it if asked |
| Video is black or shows the desktop | Wrong device, or browser on another screen | `devices`, pick the screen the browser is on; re-measure geometry |
| Video shows the wrong area | Window moved, zoom changed, wrong `dpr` | Re-run geometry + `crop`; start a new part |
| Video includes other apps / notifications | Full-window or full-screen crop; Do Not Disturb off | Use `--area page`; ask for Do Not Disturb; cut the part out with `@START-END` |
| `Selected pixel format is not supported` warning | avfoundation default | Harmless; the script asks for `nv12` |
| `stop` says no pid file | Different `--out` than `start`, or already stopped | Use the exact same `--out`; `status` shows if it's still running |
| Raw part shorter than wall time | macOS sends frames only on change | Expected; take cut points from `frame --at` |
| Final video is long and dull | Waits kept | Raise `--speedup` (30–40); or trim parts |
| Final file too big to share | Full Retina size | `--max-width 1920` (or 1280), `--crf 23` |
| Extension's own screenshot shows a grey box over typed text | Screenshot artefact of a focused field | Check the recording or read the value with JS before calling it a bug |
| Session expired mid-run | App logged out | Stop the part, ask the user to sign in, continue into a new part, cut the login screens out |
