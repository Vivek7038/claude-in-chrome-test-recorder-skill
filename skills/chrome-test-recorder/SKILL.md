---
name: chrome-test-recorder
version: 1.0.0
description: "Test the changes you haven't tested yet in a real browser with Claude in Chrome, and record the whole run as a high-resolution MP4 (FFmpeg screen capture, cropped to the page, idle waits sped up), plus a short report. Use when the user says 'test my changes in the browser', 'record the test', 'end-to-end test with video', 'prove it works', 'make a demo video of the flow', or triggers /chrome-test-recorder. Needs the Claude in Chrome extension (mcp__claude-in-chrome__* tools), FFmpeg 6+ and Python 3.9+; macOS first-class, Linux X11 and Windows best-effort."
tags: [testing, browser, claude-in-chrome, ffmpeg, screen-recording, e2e]
---

# chrome-test-recorder

Drive the app in Chrome with the `mcp__claude-in-chrome__*` tools, while FFmpeg records the page in the background.
**The recording costs no tokens**; tokens go only on driving the browser, so drive it cheaply (§ Token budget).

`<skill>` below is this file's folder. Every script prints one JSON line. `python3 <skill>/scripts/recorder.py --help`.

## Workflow (in this order)

1. **Scope: what is untested.** `git status --short`, `git diff --stat`, and `git log --oneline <base>..HEAD` (base =
   the branch it was cut from; ask if unclear). Map each change to a screen and a user action. Skip changes that unit
   tests already cover and that have no visible effect. Write the plan from `templates/test-plan.md` into the output
   folder: steps, expected result per step, and **what data the run will create or change**.
2. **Ask once, then go.** Show the plan in ≤10 lines and get one "go". Also ask the user to: grant Screen Recording
   permission if the OS asks, turn on Do Not Disturb, bring the Chrome window to the front and leave it alone.
   Never click OS permission prompts yourself.
3. **Open the app.** `tabs_context_mcp` → new tab → the local dev URL (§ Rules). If you land on a login / OTP page,
   **stop and ask the user to sign in**; never type passwords or codes.
4. **Measure, then start recording.** Run the geometry snippet (`references/recording.md` § Geometry) with
   `javascript_tool`, then:
   `recorder.py devices` (macOS: which `Capture screen N` the browser is on) →
   `recorder.py crop --geometry '<json>'` → `recorder.py start --out <dir>/part-1.mov --crop <W:H:X:Y> --device <N>`.
   Do a 3-second test (`start`, scroll, `stop`, `frame --at 1`, look at the one frame) the first time on a machine.
5. **Run the plan.** Batch actions; assert with text, not pictures (§ Token budget, `references/browser-driving.md`).
   Log each step's result as you go (pass / fail / note). On a bug: note it, keep going if you can.
6. **Interruptions.** Session expired, page crashed, you need the user: `recorder.py stop --out <part>`, ask, then
   continue into `part-2.mov` with a fresh `crop` (the window may have moved).
7. **Stop and finish.** `recorder.py stop` → find cut points for junk (login screens, mistakes) with `frame --at T`
   (small PNGs, look only at the ones you need) → `recorder.py finalize --out <dir>/<name>.mp4 part-1.mov@0-492 part-2.mov`
   (drops unchanged frames, up to `--speedup` 20× on waits; clicks stay real time) → `recorder.py sheet <video>` and view
   that **one** image to confirm order and that nothing private is visible.
8. **Report.** Fill `templates/test-report.md` next to the video. Reply with: video path, duration / size, pass / fail
   per step, findings (bugs vs. backend vs. test mistakes), what was not covered.

## Output folder

`<repo root>/test-recordings/<YYYY-MM-DD>-<slug>/` with `plan.md`, `part-*.mov` (raw), `<slug>.mp4`, `report.md`.
Suggest adding `test-recordings/` to `.gitignore`. **Never delete recordings**, raw parts included, unless the user
asks. Never write outside the workspace (no /tmp, no scratch dirs).

## Rules

- **Local only by default:** `localhost`, `127.0.0.1`, `*.localhost`, `*.test`. Any other host only if the user names
  it in this request. Never production.
- **The user authorizes the browser:** only run when asked in the current request (or via this skill's trigger).
- **No secrets:** never type passwords, OTPs, card or ID numbers. Test values only from the project's own fixtures.
- **Side effects:** say up front what the run creates (records, messages, emails, payments in test mode). Never delete
  data, publish, share with real people or send messages unless the plan says so and the user said go.
- **Privacy:** record the page area only (`--area page`), never the full screen; delete only your own throwaway
  probe captures that showed anything outside the page, and tell the user.
- **No JS dialogs:** don't click things that open `alert` / `confirm`; they freeze the extension.
- **Stuck = stop:** if a click or tool fails 2–3 times, stop and ask instead of looping.
- **Report honestly:** a test you didn't run is "not covered"; something the backend did slowly is not a UI bug;
  your own typing mistake is not an app bug (re-check before reporting).

## Token budget

| Do | Instead of |
|---|---|
| `find` / `read_page` (`filter: interactive`) to get `ref`s, click by `ref` | screenshots to locate things |
| `browser_batch` 3–8 actions per call | one tool call per action |
| `javascript_tool` returning short text (status, counts, titles) | screenshots to check a result |
| screenshots at `scale: 0.3–0.5`, only at checkpoints or when layout is the point | full-size screenshots |
| waits as `wait 10` ×N inside one batch, then one JS read | polling with screenshots |
| one contact sheet of the final video | watching frames one by one |

Rough target: under ~25 screenshots for a 10-step flow. Details: `references/browser-driving.md`.

## References

| File | Open when |
|---|---|
| `references/browser-driving.md` | driving patterns, waits, JS checks, login, flaky UI |
| `references/recording.md` | geometry snippet, crop maths, devices per OS, encoders, finalize options |
| `references/troubleshooting.md` | black video, wrong area, ffmpeg exits, permission, huge files |
| `templates/test-plan.md`, `templates/test-report.md` | steps 1 and 8 |
