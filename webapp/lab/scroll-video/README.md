# DZ Scroll Video Lab

This route is intentionally isolated from the DZ production UI.

## Media contract

Generated media belongs in `webapp/lab/scroll-video/frames/` and is not present until a real DZ source video is selected.

The engine expects:

```text
frames/
  manifest.json
  frame_0001.webp
  frame_0002.webp
  ...
```

`manifest.json`:

```json
{
  "frameCount": 240,
  "pattern": "frame_%04d.webp"
}
```

Use the repo skill at `.agents/skills/scroll-video-website/SKILL.md` to inspect the source video, choose the actual frame cadence, extract optimized WebP frames, record the measured frame count, and verify payload size. Do not commit placeholder or unrelated media.

## Verification

The Playwright fixture supplies tiny in-memory frame responses only during tests, so Chromium and iPhone WebKit can verify the scroll engine before real DZ media is chosen.

Run:

```text
npx playwright test tests/e2e/scroll-video-lab.spec.js --project=chromium-mobile
npx playwright test tests/e2e/scroll-video-lab.spec.js --project=webkit-iphone
```
