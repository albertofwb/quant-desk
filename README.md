# QUANT·DESK

A simulated six-agent trading desk rendered as a phosphor-green terminal.

**[Live demo](https://quant-desk-18q.pages.dev)** · **[source](https://github.com/albertofwb/quant-desk)** · zero dependencies · one HTML file.

> **Everything on screen is simulated.** No wallet, no keys, no exchange connection, no orders.
> The status bar says `sim · illustrative` and the footer says `read-only feed · no keys`.
> The P&L curve is a seeded random walk with two scripted events (a fill and a vetoed entry).

## What this is

A visual study: a "trading desk" dashboard in the language of a 1980s green-screen
terminal — status dots, a growing equity sparkline, per-agent latency bars, a
streaming handoff log, a two-row market tape, an exposure gauge, and position rows
that mark-to-market every frame.

It was built after seeing an agent-trading screenshot float around, and wanting the
*effect* without the unverifiable claims. So: real animation, honest labels.

## Run it

No build step, no framework, no network calls:

```sh
python3 -m http.server 8000
# or just open index.html directly
```

## How it works

- **`index.html`** — the whole thing: CSS custom properties for the palette, one
  `<script>` with a `requestAnimationFrame` loop, and an SVG sparkline whose path is
  recomputed each frame. The loop runs on a 9-second timeline that restarts, so the
  page is always mid-story.
- **`render/quantdesk.py`** — the same design rendered frame-by-frame with Pillow and
  encoded to MP4 with ffmpeg. Use it to export video instead of a live page:

  ```sh
  python3 render/quantdesk.py test    # three still frames
  python3 render/quantdesk.py         # 270 frames -> quantdesk.mp4
  ```
  Requires Pillow + numpy + ffmpeg on PATH.
- **`preview.mp4`** — the output of the command above (1080×1440, 30 fps, 9 s).

## Design notes

| Element | Choice | Why |
|---|---|---|
| Palette | near-black `#05080a`, phosphor `#39ff88`, amber `#ffb21a`, alarm `#ff4a3e` | green is the terminal, amber is "warning", red is used exactly once — the veto |
| Type | single monospace stack, all caps for labels | no second typeface: a terminal has one |
| Density | 14 log lines, 6 agents, 2 positions, 2 tape rows | enough to read as busy, few enough to read at all |
| Motion | counter drift, typing caret, tape scroll, blinking status dots, 3 % flicker | idle motion only — nothing moves fast enough to pull the eye off the numbers |
| Honesty | `sim · illustrative` badge, `no keys` footer | the visual is the point; the numbers are not evidence |

## Deploy

Static, so anything works. This repo is deployed to Cloudflare Pages:

```sh
npx wrangler pages deploy . --project-name quant-desk
```

## License

MIT. Take the aesthetic, leave the fake numbers.
