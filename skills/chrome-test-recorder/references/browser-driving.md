# Driving the browser cheaply

## Start

1. Load every tool you need in **one** `ToolSearch`: `tabs_context_mcp, tabs_create_mcp, navigate, computer, find,
   read_page, javascript_tool, browser_batch, form_input` (+ `read_network_requests`, `read_console_messages` for
   debugging).
2. `tabs_context_mcp` first; work in a new tab unless the user points you at one. Don't close the tab at the end; the
   user may want it.

## Finding and clicking

- `find` with a plain description ("Save button in the page header") → `ref`s. Click with `{"action":"left_click","ref":...}`.
- Off-screen ref: `scroll_to` first. Menus and pop-ups render at the end of `<body>`; `find` still sees them.
- Use coordinates only from a screenshot taken *in this state*; scaled screenshots report the full-size frame to use.
- Typing: click the field by `ref`, then `type`. Check the value with JS before submitting:
  `document.querySelector('textarea[aria-label="..."]').value`. Clicking a field by coordinates can miss, and the
  text then goes nowhere; don't report that as an app bug.

## Checking results with text

Return only what you need, shortened:

```js
[document.querySelector('h1')?.textContent,
 document.querySelector('[role=status], .badge')?.textContent,
 location.pathname].join(' | ')
```

- Lists: `[...document.querySelectorAll(SEL)].map(e => e.innerText.replace(/\n/g,' | ').slice(0,120))`.
- Toasts disappear: read them in the same batch as the click.
- Layout claims (alignment, overflow): measure with `getBoundingClientRect()` instead of eyeballing.

## Waiting for slow things (jobs, agents, emails)

One batch: `wait 10` × 6, then one JS read of the status. Repeat a few times. If nothing changes, reload once to tell
a stale page from a stuck backend, check the app's own log or events view, and report the timing as a backend note.
Waits are free in the video: `finalize` speeds them up.

## Screenshots

- `scale: 0.3–0.5`. Full size only to read small text or check a visual detail.
- Take one at real checkpoints: after the page first loads, after each step whose result is visual, at the end.
- `zoom` on a region instead of a full screenshot when checking one control.

## Network and console

- `read_network_requests` with `urlPattern` (e.g. `/api/`) shows URL, method, status. Tracking starts on first call,
  so call it once (`clear: true`) before the action you want to watch. Bodies aren't returned.
- `read_console_messages` with a `pattern` regex; never dump the whole console.

## When to stop and ask

Login / OTP / CAPTCHA pages; OS or browser permission prompts; an action that would send, publish, delete, pay or
share outside the plan; the same click failing 2–3 times; a page that won't load.
