# Listening-test kit: from our test to a product for the course (plan, 29-Nov-2026)

Dedicated public repo since 29-Nov-2026 (`MadsRudolph/listening-test-kit`).

**Goal:** turn the Group 10 listening test (control panel + phone form + MiniDSP over USB + results) into a
kit that any 34870 group can use for its own loudspeaker. Present it to the course staff **after the
oral exam (9–10 Dec)** with a live demo in the IEC room, a guide and a short deck.

**Decided (29-Nov):**
- **A generic kit**: a group describes its test in **one file**, and the kit builds the rest from it. Our System D test ships as the worked example.
- **The course hosts it on its own Cloudflare account** (free tier), with a setup script. It will not run on `madsrudolph.dev`.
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
  "title": "System D listening test", "course": "34870", "group": "Group 10",
  "dsp": { "type": "minidsp-2x4hd", "outputs": { "woofer": 0, "midtw": 1 }, "design": { "woofer": -5.8, "midtw": 0 } },
  "tracks": [ { "id": "t1", "name": "Track 1", "about": "female vocal", "file": "…", "spotify": "…", "start": "1:10", "length": 90 } ],
  "parts": [
    { "id": "A", "kind": "rate",    "tracks": ["t1","t2","t3","t4"], "questions": ["bass_amount","bass_quality","natural","treble_amount","treble_smooth","clarity","overall"] },
    { "id": "B", "kind": "blind",   "play": ["t2","t3"], "questions": ["bass_amount","overall"], "ask_best": true,
      "conditions": { "L": { "woofer": -11.6 }, "D": { "woofer": -5.8 }, "H": { "woofer": 0 } }, "samples": ["D","D","L","H"] },
    { "id": "C", "kind": "blind",   "play": ["t4","t2"], "questions": ["treble_amount","treble_smooth","overall"], "ask_pref": true,
      "conditions": { "R8": { "by_hand": "Rp 8.2 Ω" }, "R3": { "by_hand": "Rp 3.3 Ω" } }, "samples": ["R8","R3"] }
  ]
}
```

- **Conditions** are either **set over USB** (gain per DSP output, later maybe a preset) or **by hand** (a text the operator
  sees, then "✓ Set done"). Every kind of change a group needs then fits one of these two.
- **Orders** are generated, not typed: balanced across sessions (Latin square) for group sessions, random per round
  when solo. The server keeps the order; the page and the phone never see it.
- **Question library** with the scales (amount −2..+2, quality 1–5, overall 0–10), plus free text, so a group picks
  questions instead of writing HTML.
- A **validator** (`kit check tests/x.json`) explains mistakes in plain words before anything runs.

## Phases

| # | Phase | Result | Done when |
|---|---|---|---|
| 0 | **Freeze** | tag the current version `v0-group10`; it keeps working for any more sessions of ours | tag pushed |
| 1 ✅ | **Test format** (done 29-Nov: `kit/`, `examples/system-d/test.json`, 40 tests; all 97 recorded hidden conditions decode the same) | schema + validator + `tests/system-d.json` (our test) | the engine produces **exactly** our current orders, and re-reading the 18-Nov and 26-Nov CSVs gives the same decoded results (regression tests) |
| 2 | **Server** | the Worker reads the definition: validation, orders, results page, CSV, solo, tune | all current server behaviour reproduced from `system-d.json`; second example test (e.g. a 2-condition crossover test) also works |
| 3 | **Phone form** | the form and tune page are built from the definition | our form looks and behaves as now; the second example works without code changes |
| 4 | **Control panel** | Steps, Tracks and Solo views built from the definition; USB vs by-hand conditions | rehearsal (`--test`) of both examples; a real run in the IEC room |
| 5 | **Analysis** | generic `kit analyze` → figures + a short PDF report per test | our 26-Nov figures reproduced |
| 6 | **Setup for a new course** | `kit deploy` (creates KV, Durable Object, admin key, deploys to the course's Cloudflare) + `kit setup-pc` (mpv, ffmpeg, minidsp-rs, udev) | done from scratch on a **fresh** Cloudflare account and a clean user on the laptop, following only the guide |
| 7 | **Docs** | teacher guide (what it is, cost 0, privacy), group guide (write your test file), operator guide (session day), troubleshooting; operator sheet + paper questionnaire generated from the definition | a group that never saw it can set up a test from the docs alone |
| 8 | **Product polish** | name, licence, nothing personal (no domain, names, keys), screenshots, one install command | clean `git clone` → working demo in `--test` mode |
| 9 | **Pitch** | 10-min live demo script for the IEC room, short deck, one-page handout; our results as the case study | rehearsed once end to end |

**Order and timing:** phase 0 now, then phases 1–3 (the core work) as exam prep allows until 8 Dec. The oral
and the 34840 written exam (11 Dec) come first. Phases 4–9 follow after 11 Dec, with the demo in the IEC room
before the January course starts. Phase 1 matters most, because every later phase reads the format it defines.

## Points to settle along the way

- **Name** for the kit (now "listening test control panel").
- **Licence and ownership:** an open licence (MIT) is simplest for the course to adopt. Check with the staff whether
  they want it under a DTU/course GitHub organisation.
- **Privacy** (a selling point for teachers): answers are anonymous (session + seat, no names), stored in the
  course's own Cloudflare KV, and deletable by the course.
- **Music:** Spotify needs a logged-in account and cannot be levelled or made mono, so local files (cut with
  `make_excerpts.py` to −23 LUFS) are the recommended source. Copyright: groups bring their own files and
  nothing goes in the repo.
- **Other DSPs:** only the MiniDSP 2x4 HD is automated. Without it, every condition falls back to "by hand"
  (the operator is told what to set), so the kit still works with any amplifier or DSP.
- **Hardware the course owns:** the kit assumes the IEC room's MiniDSP 2x4 HD, a USB DAC and the amplifier. Write down the
  exact chain once and put it in the teacher guide.
