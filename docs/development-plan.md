# Listening-test kit: from our test to a product for the course (plan, 29-Nov-2026)

Dedicated public repo since 29-Nov-2026 (`MadsRudolph/listening-test-kit`).

**Goal:** turn the Group 10 listening test (control panel + phone form + results, with the MiniDSP over USB as an
optional extra) into a kit that any 34870 group can use for its own loudspeaker. Present it to the course staff **after the
oral exam (9–10 Dec)** with a live demo in the IEC room, a guide and a short deck.

**Decided (29-Nov):**
- **A generic kit**: a group describes its test in **one file**, and the kit builds the rest from it. Our System D test ships as the worked example.
- **The course hosts it on its own Cloudflare account** (free tier), with a setup script. It does not depend on any one person's site.
- **The pitch comes after the exam.**

## What exists now (works, proven in the IEC room)

| Part | Status |
|---|---|
| Control panel (`control-panel/`, Python + one HTML page) | plays local files or Spotify, step-by-step session flow, blind orders, MiniDSP gains over USB, solo mode driven from the phone |
| Phone form + server (`web/`, Cloudflare Worker, KV, Durable Object) | questionnaire, solo round, tune-by-ear page, results page + CSV with the blind conditions decoded |
| MiniDSP 2x4 HD over USB (minidsp-rs) | gains and the System D crossover, confirmed on the real box 27-Nov |
| Paper backup | operator sheet + questionnaire (LaTeX) |
| Analysis | `analyze_listening.py` (figures + numbers), still in the private course repo |
| Data | test 1 (18-Nov), test 2 (26-Nov), solo round 1S (27-Nov): kept private, the listeners' answers are not published |

**What stops reuse:** the test itself is written into the code. That covers the parts A/B/C, the four tracks, the order
tables, the levels L/D/H (−11.6/−5.8/0), the Rp swap, the questions, "Group 10 / System D" and the
domain. It is spread over about 4,900 lines in the panel, the server, the form and the analysis.

## The core idea: one test-definition file

`tests/<name>.json` (one per group/test), for example:

```jsonc
{
  "kit": 1,
  "test": { "title": "System D listening test", "course": "34870", "group": "Group 10" },
  "settings": { "woofer": { "label": "Woofer level", "unit": "dB", "range": [-18, 0] },
                "Rp":     { "label": "Rp (tweeter series resistor)" } },
  "design":   { "woofer": -5.8, "Rp": "8.2 Ω" },
  "automation": { "minidsp_2x4hd": { "woofer": 0 } },          // optional: leave out and everything is by hand
  "tracks": [ { "id": "track1", "name": "Track 1", "about": "female vocal", "file": "…", "start": 11, "length": 70 } ],
  "parts": [
    { "id": "A", "kind": "rate",  "tracks": ["track1", "…"], "questions": ["bass_amount", "…", "overall"] },
    { "id": "B", "kind": "blind", "play": ["track2", "track3"], "questions": ["bass_amount", "overall"], "final": "best",
      "conditions": { "L": { "set": { "woofer": -11.6 } }, "D": {}, "H": { "set": { "woofer": 0 } } },
      "samples": ["D", "D", "L", "H"] },
    { "id": "C", "kind": "blind", "play": ["track4", "track2"], "questions": ["treble_amount", "overall"], "final": "preference",
      "conditions": { "R8": {}, "R3": { "set": { "Rp": "3.3 Ω" } } }, "samples": ["R8", "R3"] }
  ]
}
```

- **The core is the blind test, not the hardware.** A condition is "the design plus these changes", and by default
  the operator makes every change by hand: the panel says what to set and waits for "✓ Set done". So the kit
  works with any loudspeaker, amplifier or DSP.
- **Automation is an optional add-on.** The `"automation"` section hands some settings to a device; today the
  MiniDSP 2x4 HD over USB for gains. It saves the operator work and makes **solo rounds** possible (nobody outside).
  The checker refuses a solo part that still needs a change by hand. More devices can be added later the same way.
- **Orders** are generated, not typed: balanced across sessions (Latin square) for group sessions, random per round
  when solo. The server keeps the order; the page and the phone never see it.
- **Question library** with the scales (amount −2..+2, quality 1–5, overall 0–10), plus free text, so a group picks
  questions instead of writing HTML.
- A **validator** (`kit check tests/x.json`) explains mistakes in plain words before anything runs.

## Phases

| # | Phase | Result | Done when |
|---|---|---|---|
| 0 | **Freeze** | tag the current version `v0-group10`; it keeps working for any more sessions of ours | tag pushed |
| 1 ✅ | **Test format** (done 29-Nov: `kit/`, `examples/system-d/test.json`, 48 tests; all 97 recorded hidden conditions decode the same; settings by hand by default, MiniDSP as optional automation) | schema + validator + `tests/system-d.json` (our test) | the engine produces **exactly** our current orders, and re-reading the 18-Nov and 26-Nov CSVs gives the same decoded results (regression tests) |
| 2 ✅ | **Server** (done 29-Nov: Worker reads `web/src/plan.js`; byte-identical CSV to the frozen server; crossover demo runs on the same code) | the Worker reads the definition: validation, orders, results page, CSV, solo, tune | all current server behaviour reproduced from `system-d.json`; second example test (e.g. a 2-condition crossover test) also works |
| 3 ✅ | **Phone form** (done 29-Nov: form + tune page from `GET /api/plan`, which hides orders and conditions; browser test: same answers as the frozen form, group and solo) | the form and tune page are built from the definition | our form looks and behaves as now; the second example works without code changes |
| 4 ✅ | **Control panel** (done 29-Nov: `--test-file`; script, orders, setup, MiniDSP limits/filters from the plan; same steps, cues and gains as the frozen panel; crossover demo runs all by hand; still to do: a real run in the IEC room) | Steps, Tracks and Solo views built from the definition; every change by hand, unless automation is configured (then the MiniDSP view and solo mode appear) | rehearsal (`--test`) of both examples; a real run in the IEC room |
| 5 ✅ | **Analysis** (done 29-Nov: `kit analyze` → numbers, figures, report.html; paired differences with 95 % CI; versions per test day; same means as the 18/26-Nov analysis) | generic `kit analyze` → figures + a short PDF report per test | our 26-Nov figures reproduced |
| 6 ✅ | **Setup for a new course** (done 29-Nov: `kit deploy`, `kit results`, `kit undeploy`, `kit setup-pc`, panel `--admin-key`; real trial on a Cloudflare account, then removed; still open: a fresh account + clean PC user before the pitch) | `kit deploy` (creates KV, Durable Object, admin key, deploys to the course's Cloudflare) + `kit setup-pc` (mpv, ffmpeg; minidsp-rs + udev only with `--minidsp`) | done from scratch on a **fresh** Cloudflare account and a clean user on the laptop, following only the guide |
| 7 ✅ | **Docs** (done 29-Nov: teacher, group and operator guides; `kit sheets` prints the questionnaire and operator sheet; a docs-only trial by a fresh agent passed on the first try, and its 16 remarks were fixed) | teacher guide (what it is, cost 0, privacy), group guide (write your test file), operator guide (session day), troubleshooting; operator sheet + paper questionnaire generated from the definition | a group that never saw it can set up a test from the docs alone |
| 8 ✅ | **Product polish** (done 29-Nov: name kept, MIT licence, nothing personal, tidy layout, README as a product page; a clean clone passes the quick start and 84 tests) | name, licence, nothing personal (no domain, names, keys), screenshots, one install command | clean `git clone` → working demo in `--test` mode |
| 9 ✅ | **Pitch** (material done 29-Nov: a 10-slide deck as a private page, `docs/handout.html` (one A4 page), `docs/demo-script.md`; still to do: rehearse it once end to end) | 10-min live demo script for the IEC room, short deck, one-page handout; our results as the case study | rehearsed once end to end |

**Order and timing:** phase 0 now, then phases 1–3 (the core work) as exam prep allows until 8 Dec. The oral
and the 34840 written exam (11 Dec) come first. Phases 4–9 follow after 11 Dec, with the demo in the IEC room
before the January course starts. Phase 1 matters most, because every later phase reads the format it defines.

## Points to settle along the way

- **Name** for the kit (now "listening test control panel").
- **Licence and ownership:** an open licence (MIT) is simplest for the course to adopt. Check with the staff whether
  they want it under a DTU/course GitHub organisation.
- **Privacy** (a selling point for teachers): answers are anonymous (session + seat, no names), stored in the
  course's own Cloudflare KV, and deletable by the course.
- **Music:** Spotify needs a logged-in account and cannot be levelled or made mono, so local files (the panel levels them to −23 LUFS) are the recommended source. Copyright: groups bring their own files and
  nothing goes in the repo.
- **Hardware:** none is required. The MiniDSP 2x4 HD automation is optional and off by default; other devices could be
  added as automation later if the course has them. In the pitch, show the kit by hand first, then the MiniDSP as the extra.
- **Hardware the course owns:** document the IEC room's chain once (USB DAC, amplifier, and the MiniDSP 2x4 HD
  for the optional automation) in the teacher guide, so groups know what is already there.

## After phase 9: Windows, macOS and Linux (29-Nov)

Most course PCs run Windows. The panel talks to mpv over a named pipe on Windows and a Unix socket elsewhere, lists
output devices through mpv, and uses pactl/MPRIS (Spotify control) only on Linux. `kit setup-pc` gives the install
command per OS (choco, brew, pacman/apt/dnf) and finds mpv/ffmpeg in the usual Windows folders even before a new
terminal is opened; `--install-minidsp` downloads the right minidsp-rs build. GitHub Actions runs every test plus a
real-mpv smoke test of the panel on all three for every push. Not yet tried by hand: a real Windows or Mac laptop in
the listening room, and the MiniDSP over USB from Windows or macOS.
