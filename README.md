# ScreenAudit Agent

**Drop a UI screenshot, get a structured visual audit** — layout breaks,
low contrast (WCAG), overlapping elements, clipped text, unclear hierarchy,
and undersized touch targets — each issue with severity, location, and a
concrete fix a developer can apply.

Built for developers and QA who ship interfaces faster than they can eyeball
every screen. The auditor is **NVIDIA Nemotron 3.5 Super VL**, called
**directly on Nebius Token Factory** (OpenAI-compatible API, no third-party
router) for the Nebius AI Builder Hackathon.

- **Live demo:** https://mbolang30.github.io/screenaudit-agent/
- **Model:** `nvidia/Nemotron-3.5-Super-VL` on `https://api.tokenfactory.nebius.com/v1`
- **Cost:** $0.30 / 1M input tokens, $0.90 / 1M output tokens — a typical
  audit (~5k in / ~1k out) costs roughly **$0.0024**.

## Honest status (read this first)

- ✅ Web UI deployed (GitHub Pages), sample mode fully working offline.
- ✅ CLI + local server implemented; 15 offline tests passing.
- ✅ Example screenshot with five intentional defects in `examples/`.
- ✅ **First live model call succeeded 2 Jan 2027.** Builder Program
  Token Factory credit ($25, no card) was claimed 1 Jan 2027; the live
  audit of `examples/broken-ui.png` returned 0 critical / 2 high /
  1 medium (882 tokens in, 3328 out). Full record:
  `examples/live-report-2027-01-02.md`. It caught 3 of the 5 intentional
  defects and missed low-contrast text and misaligned price cards —
  recorded honestly, not edited.
- The offline example output remains a **hand-written sample, labelled
  SAMPLE**, kept next to the real report so judges can compare.

Nothing here claims a live result that hasn't happened.

## Try it

### Sample mode (offline, $0, no key)

Open the [live demo](https://mbolang30.github.io/screenaudit-agent/), click
**Load example screenshot**, then **Run sample audit**. Or from the CLI:

```bash
python3 audit.py --sample                 # labelled sample JSON
python3 audit.py --sample --format md     # Markdown report
python3 audit.py --sample --format html --out report.html
```

### Live mode (needs a Nebius Token Factory API key)

Three equivalent paths, all calling Token Factory directly:

1. **Browser (demo page):** paste your key into the demo; it is used only in
   that tab, sent only to `api.tokenfactory.nebius.com`, never stored.
   If the browser blocks the call (CORS/network), the UI says so and points
   to the local server.
2. **Local server (recommended):** key stays server-side, never in the browser.
   ```bash
   NEBIUS_API_KEY=... python3 server.py    # http://127.0.0.1:8765
   ```
   Without a key the server still serves the UI and sample mode, and the
   live endpoint answers `503` with an honest explanation.
3. **CLI:**
   ```bash
   NEBIUS_API_KEY=... python3 audit.py screenshot.png --format md
   NEBIUS_API_KEY=... python3 audit.py --url https://example.com/ui.png \
       --context "mobile checkout screen"
   ```

No key = no network call and $0 spent; the CLI exits with a clear message.

## How it works

```
screenshot ──▶ audit.py / app.js ──▶ POST api.tokenfactory.nebius.com/v1/chat/completions
                                        model: nvidia/Nemotron-3.5-Super-VL
                                        image as data URL + structured audit prompt
             ◀── JSON report {summary, issues[{severity, category,
                               location, problem, fix}]}
             ──▶ validated + sorted by severity ──▶ JSON / Markdown / HTML / web table
```

- `audit.py` — core: prompt, payload, strict report validation, renderers, CLI.
  Stdlib only, zero dependencies.
- `server.py` — stdlib local server; proxies `/api/audit` with the key from
  the environment, `GET /api/health` reports live/sample status.
- `index.html` / `app.js` / `style.css` — static UI (drag & drop, paste,
  preview, sample mode, bring-your-own-key live mode) served by GitHub Pages.
- `examples/` — `broken-ui.html` + `broken-ui.png`: a shop page we built with
  five intentional defects (badge overlapping the checkout button, ~2.0:1
  body text, clipped heading, 24px touch targets, misaligned price cards),
  plus the labelled `sample-report.json`.
- `tests/` — 15 offline tests: payload shape, schema validation (bad JSON,
  unknown severity, missing fields), severity sorting, HTML escaping,
  sample labelling, and no-key-no-call behaviour for CLI and server.

```bash
python3 -m unittest discover -s tests -v
```

## Winners-lesson checklist

- [x] **Deployment proven first** — demo live on GitHub Pages before feature work.
- [x] **Platform-native core** — direct Nebius Token Factory runtime calls to
  Nemotron 3.5 Super VL, no router; meaningful use of the NVIDIA vision model.
- [x] **Verifiable real usage** — first live Token Factory call 2 Jan 2027,
  real report in `examples/live-report-2027-01-02.md` beside the labelled
  sample; caught 3/5 intentional defects, misses recorded.
- [x] **Complete, honest presentation** — this README, MIT license, labelled
  sample, stated limitations. (Demo video <3 min still to record before submit.)
- [x] **Judging requirements completable with own resources** — free tier
  credits cover thousands of audits; no card, no X/TikTok, no paid services.

## Roadmap to submission (deadline 12 Mar 2027)

1. ~~Claim Builder Program credits; run first live audit; commit the real
   report next to the sample.~~ Done 1–2 Jan 2027.
2. Report quality pass: multi-screenshot batch, before/after re-audit diff.
3. Record <3 min demo video; write Devpost entry; submit in the first week
   of March 2027.

## License

MIT — see [LICENSE](LICENSE).
