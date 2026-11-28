# claude-in-chrome-test-recorder-skill

An [Agent Skill](https://agentskills.io) for Claude Code: test your untested changes in a real browser with
**Claude in Chrome**, and get a **high-resolution MP4 of the whole run** plus a short report.

- **Recording costs no tokens.** FFmpeg captures the screen in the background, cropped to the browser page (no tabs,
  URL bar, other windows or notifications). Claude only spends tokens driving the browser, and the skill keeps that
  low: element refs instead of screenshots, batched actions, text checks via JavaScript.
- **Watchable output.** Waits (jobs, agents, page loads) are sped up automatically; clicks and typing play in real time.
- **Safe defaults.** Local dev URLs only, never types secrets, stops at login / OTP, asks before anything with side
  effects, never deletes recordings.

## Requirements

- Claude Code with the Claude in Chrome extension (`mcp__claude-in-chrome__*` tools)
- FFmpeg 6+ and Python 3.9+ (standard library only)
- macOS (first-class), Linux X11 / Windows (best effort)

## Install

### Claude Code plugin (recommended)

Inside Claude Code:

```
/plugin marketplace add Vivek7038/claude-in-chrome-test-recorder-skill
/plugin install chrome-test-recorder@vivek7038-chrome-test-recorder
```

Or from your shell:

```bash
claude plugin marketplace add Vivek7038/claude-in-chrome-test-recorder-skill
claude plugin install chrome-test-recorder@vivek7038-chrome-test-recorder
```

The skill then runs as `/chrome-test-recorder:chrome-test-recorder`, or just ask for it in plain words.

### Any agent, with the skills CLI

```bash
npx skills add Vivek7038/claude-in-chrome-test-recorder-skill
```

Installs into Claude Code, Cursor, Codex, OpenCode and other agents that read `SKILL.md` skills. Add `-g` for a global
install or `-a claude-code` to pick one agent.

### Manually

```bash
git clone https://github.com/Vivek7038/claude-in-chrome-test-recorder-skill.git
# for all your projects
cp -r claude-in-chrome-test-recorder-skill/skills/chrome-test-recorder ~/.claude/skills/
# or for one repo
cp -r claude-in-chrome-test-recorder-skill/skills/chrome-test-recorder <repo>/.claude/skills/
```

Then ask: *"test my untested changes in the browser and record it"* or run `/chrome-test-recorder`.

## What you get

```
test-recordings/2026-01-31-checkout-flow/
  plan.md          what will be tested, and what data it creates
  part-1.mov       raw capture (kept for re-cuts)
  checkout-flow.mp4
  report.md        pass / fail per step, findings, not covered
```

## The script on its own

```bash
cd skills/chrome-test-recorder
python3 scripts/recorder.py devices
python3 scripts/recorder.py crop --geometry '{"screenX":0,"screenY":33,"outerWidth":1512,"outerHeight":888,"innerWidth":1512,"innerHeight":745,"dpr":2}'
python3 scripts/recorder.py start --out run/part-1.mov --crop 3024:1490:0:352 --device 2
python3 scripts/recorder.py stop --out run/part-1.mov
python3 scripts/recorder.py finalize --out run/flow.mp4 run/part-1.mov --speedup 20
python3 scripts/recorder.py sheet run/flow.mp4
```

## Layout

| Path | What |
|---|---|
| `.claude-plugin/` | Claude Code plugin and marketplace manifests |
| `skills/chrome-test-recorder/SKILL.md` | The workflow Claude follows |
| `skills/chrome-test-recorder/scripts/recorder.py` | FFmpeg wrapper: devices, crop, start / stop, frame, sheet, finalize |
| `skills/chrome-test-recorder/references/` | Browser-driving patterns, recording details, troubleshooting |
| `skills/chrome-test-recorder/templates/` | Test plan and test report |

## License

[MIT](LICENSE)
