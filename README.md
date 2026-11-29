# Listening-test kit

Run a blind loudspeaker listening test with a phone in every listener's hand: hidden, balanced sample orders,
an operator panel that says what to set and what to play, and results with the hidden conditions decoded.
It works with any loudspeaker and any amplifier or DSP: the operator changes the settings by hand. A MiniDSP
2x4 HD on USB can optionally take over the level changes, which also allows a listener to run a test alone.

> **Status: work in progress.** The code here runs a complete test, but it is still written for one test:
> the System D loudspeaker of Group 10 in DTU course 34870 Electroacoustics (autumn 2026). It was used in the
> IEC listening room on 18, 26 and 27 November 2026. Turning it into a kit that any group can configure with
> one file is the plan in [PRODUCT_PLAN.md](PRODUCT_PLAN.md).

## Guides

- **[Teacher guide](docs/teacher-guide.md)**: what the kit is, what a course needs (free), privacy, setting it up in 10 minutes.
- **[Group guide](docs/group-guide.md)**: describe your test in `test.json`, every field with examples, check and rehearse it.
- **[Operator guide](docs/operator-guide.md)**: the test day, solo rounds, results and troubleshooting.
- Print the paper backup and the operator sheet: `python3 -m kit sheets test.json -o sheets/` (HTML, print to A4).

## What it looks like

The listeners answer on their phones. The operator outside the room follows the control panel step by step.

<p>
  <img src="docs/screenshots/phone-start.png" width="24%" alt="Phone form: start page">
  <img src="docs/screenshots/phone-part-b.png" width="24%" alt="Phone form: rating a blind sample">
  <img src="docs/screenshots/phone-solo-sample.png" width="24%" alt="Solo round: the phone starts each sample on the PC">
  <img src="docs/screenshots/phone-tune.png" width="24%" alt="Tune page: set the levels by ear">
</p>

*Phone: the start page, rating a blind sample, a solo round where the phone starts each sample on the PC, and the
tune page (optional MiniDSP automation).*

![Control panel, Steps view: what to set, what to play, what comes after](docs/screenshots/panel-steps.png)
*Control panel, Steps view. For each step it shows what to **set** (here a level the MiniDSP sets over USB; without
automation the operator sets it and taps "Set done"), what to **play**, and what comes **after**. The row of dots
is the whole session; the hidden order is only on this screen, never in the room.*

<p>
  <img src="docs/screenshots/panel-tracks.png" width="49%" alt="Control panel, Tracks view">
  <img src="docs/screenshots/panel-solo.png" width="49%" alt="Control panel, Solo view">
</p>

*Tracks: each excerpt's start, end and loudness (levelled to −23 LUFS). Solo: the code for the phone and what plays.*

![Results page with the hidden conditions decoded](docs/screenshots/results.png)
*Results page: means per track and per hidden condition, by seat, a consistency check on the repeated sample, and
the tune-by-ear picks. The CSV has one row per answer with the condition filled in.*

All screenshots come from a rehearsal with made-up answers and generated demo audio, not from real listeners.
`tools/screenshots/make_screenshots.mjs` takes them again.

## What it does today

- **Control panel** (`control-panel/`): a small local web app on the PC outside the listening room. It plays the
  test tracks (local files levelled to −23 LUFS, or Spotify) and walks the operator through each session step by
  step with balanced blind orders: what to set, what to play, when to rate.
- **Optional MiniDSP automation**: with a MiniDSP 2x4 HD on USB the panel sets the output gains (and can load a
  crossover) by itself, using [minidsp-rs](https://github.com/mrene/minidsp-rs). Off by default.
- **Phone form and server** (`web/`): a Cloudflare Worker. Listeners answer on their phones. The results page
  and CSV fill in the blind conditions. With the MiniDSP automation on, a **solo round** lets one listener sit alone
  in the room and drive the panel from the phone, and the **tune page** lets them set the levels by ear.
- **Paper backup**: questionnaire and operator sheet (`*.tex`/`*.pdf`), check tones for a multimeter check of
  the DSP filters, `make_excerpts.py` to cut and level the excerpts.

## Try it (silent rehearsal, no hardware)

```
cd control-panel
python3 control_panel.py --test        # opens http://127.0.0.1:8771, plays to a null output
python3 control_panel.py --test --test-file ../examples/crossover-demo/test.json   # another test, all by hand
python3 -m unittest discover -s tests  # 57 tests, no network or hardware
```

Needs Python 3, `mpv`, `ffmpeg`. The full setup (the phone server, and the optional MiniDSP) is in
[control-panel/README.md](control-panel/README.md). The test it is written for is described in
[EXAMPLE_SYSTEM_D.md](EXAMPLE_SYSTEM_D.md).

## Test definitions (phase 1)

A test is described in **one file**: the settings a condition can change (a level, a resistor, a vent) and their
design values, the tracks, the questions, and each part with its hidden conditions and sample orders. Every
change is made by hand unless the optional `"automation"` section hands some settings to a device. The worked example is [examples/system-d/test.json](examples/system-d/test.json).

```
python3 -m kit check examples/system-d/test.json              # plain-language list of anything wrong, or a summary
python3 -m kit build examples/system-d/test.json -o plan.json  # the expanded plan the kit runs from
python3 -m unittest discover -s tests -t .                    # everything: kit, server, form, panel; the
                                                               # server's need Node 20+, the browser tests
                                                               # `npm install` + Chromium
```

Leave out a part's `"orders"` and the kit makes balanced ones (a Williams design, or rotations when a condition
repeats). The tests in `tests/test_system_d.py` prove that the example file describes exactly the System D test as it
was run. With `LISTENING_RESULTS_DIR` set to the private results, they also decode every recorded answer
to the same hidden condition the server did. **The server reads it (phase 2).** Build the plan into the Worker, then deploy:

```
python3 -m kit build examples/system-d/test.json -o web/src/plan.js
cd web && npx wrangler deploy
```

`tests/worker/` runs the Worker in Node with in-memory storage. Built from the System D file it must give a
byte-identical results CSV to the frozen original server (`tests/legacy/worker_v0.js`), and accept and refuse the same
submissions. A second, made-up test ([examples/crossover-demo](examples/crossover-demo/test.json): two seats, no
automation, orders made by the kit) runs on the same code.

**The phone form and the tune page read it too (phase 3).** The server hands the pages a public plan
(`GET /api/plan`) with the questions and the shape of each part, but never the orders, the conditions or the
settings behind them: listeners only ever see "Part B · Sample 2". `web/public/steps.js` turns it into the pages.
`tests/browser/` fills in the frozen System D form and the new one with the same choices, in a group session and in
solo rounds (with a stand-in for the panel): the stored answers are identical and every page reads the same, except
the start page, which now works out the length from the tracks.

**And the control panel (phase 4):** `python3 control_panel.py --test-file <test.json>` (default: the System D
example). The session script (`control-panel/panel_steps.js`), the order tables, the setup checklist, the "do not
change" list, the quick-play buttons, the solo round and the MiniDSP limits and crossover files all come from the
test file. Changes are made by hand, with "✓ Set done", unless the test's `automation` hands them to the MiniDSP.
`tests/worker/panel_steps.test.mjs` runs the frozen System D panel's step code next to the new one for 12 sessions
with every switch: each step plays the same tracks with the same voice cue, sends the same gains and asks for the
same changes; only wording improved (e.g. "bass −5.8 dB", which the old panel still called "−2 dB").

## Analysis (phase 5)

```
python3 -m kit analyze examples/system-d/test.json results.csv -o analysis/          # needs matplotlib
python3 -m kit analyze examples/system-d/test.json results.csv --date 2026-11-26     # one day only
```

From the server's `/results.csv` it writes `numbers.txt`, the figures and a one-page `report.html` (figures
embedded): mean (sd, n) per question, track and hidden condition; how often each condition was chosen; for every
condition the paired difference to the design per listener with a 95 % confidence interval; the repeat check when a
condition is played twice; the comments; and, when the CSV spans several days, a comparison by day. A setting
that changed between test days (a condition's `history`) is never pooled: System D's L was −7.8 dB until
26 Nov and −11.6 dB after, so the report keeps the two apart and plots each at its own level.
`tests/test_analyze.py` checks every mean (sd, n) against the original 18- and 26-Nov analysis (private data).

![Analysis figure: one line per listener against the real tweeter level](docs/screenshots/analysis-example.png)
*A figure from `kit analyze` for the crossover demo, with made-up answers: each listener's ratings against the
real setting value, and the mean.*

## Run it for your own course

**The easy way, no terminal:**

[![Deploy to Cloudflare](https://deploy.workers.cloudflare.com/button)](https://deploy.workers.cloudflare.com/?url=https://github.com/MadsRudolph/listening-test-kit)

1. Click the button. Sign in to Cloudflare (a free account is enough) and connect GitHub. Give the project a name of
   its own (an existing Worker with the same name would be replaced) and leave the build command empty.
2. Cloudflare copies the kit into your GitHub, creates the answers store and asks for an **admin key**: type a long
   random text and keep it (it opens your results page). Then it deploys and shows your address.
3. Describe your test: edit **`test.json`** in your copy on GitHub (it starts as the System D example). Every saved
   change rebuilds and redeploys by itself; a mistake in the file stops the build and the build log says what is wrong.
Tried for real on 29 Nov 2026: the button deployed the kit into a new private repository in under a minute (Cloudflare's
build machine ran the kit's build step, created the answers store and the solo room); the admin key, the results, a solo
round and a decoded made-up answer all worked; an edit of `test.json` pushed to that repository was live 44 s later.
The trial was removed afterwards.

4. On the lab PC: `git clone` your copy, `python3 -m kit setup-pc`, put the admin key in `web/.admin-key`, set
   `"server"` in `test.json` to your address, and start the panel: `python3 control-panel/control_panel.py`.

**The terminal way** (any Linux PC with Node 20+):

```
python3 -m kit setup-pc [--minidsp]                       # the lab PC: what is missing and how to install it
npx wrangler login                                        # once, with the course's Cloudflare account (free tier)
python3 -m kit deploy test.json --name our-test-2027 [--domain listening.example.org]
python3 control-panel/control_panel.py --admin-key deployments/our-test-2027.admin-key
python3 -m kit results our-test-2027 -o results.csv       # after the sessions
python3 -m kit analyze test.json results.csv -o analysis/
python3 -m kit undeploy our-test-2027                    # at the end of the course: removes it, answers included
```

`kit deploy` builds the phone form and server from the test file into `build/<name>/` (the repo is not changed),
finds or creates the answers store, deploys, and sets a new random admin key, kept in `deployments/<name>.admin-key`
(git-ignored; it opens the results page). Running it again updates the same deployment. `--dry-run` builds and checks
everything without uploading. (`web/wrangler.jsonc` is the original System D deployment; `kit deploy` writes its own.)
Tried for real on 29 Nov 2026: a throwaway deployment of the crossover demo on a Cloudflare account (workers.dev),
a made-up answer submitted, `kit results` downloaded it with the hidden conditions decoded, then it was removed.
A new answer can take up to a minute to show in the results (Cloudflare KV lists are eventually consistent).

Not in this repository: music (bring your own files) and listeners' answers. The System D example includes its spoken
cues (`examples/system-d/cues/`: `a1.wav` "Part A, track one", `rb3.wav` "please rate sample three", `end.wav` …);
a test names its own cue folder with `"cues"`, and the panel plays the files that exist and skips the rest.