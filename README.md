# listening-test-kit

[![tests on Windows, macOS and Linux](https://github.com/MadsRudolph/listening-test-kit/actions/workflows/tests.yml/badge.svg)](https://github.com/MadsRudolph/listening-test-kit/actions/workflows/tests.yml)

Run a **blind loudspeaker listening test** with a phone in every listener's hand: hidden, balanced sample orders, an
operator panel that says what to set and what to play, a results page with the hidden conditions decoded, and an
analysis with confidence intervals at the end. A group describes its whole test in **one file**, `test.json`; the kit
builds everything else from it.

It works with any loudspeaker, amplifier or DSP: the operator makes the changes by hand, guided by the panel. A MiniDSP
2x4 HD on USB can optionally make level changes by itself, which also lets one listener run a test alone.

Built for DTU course 34870 Electroacoustics, where it ran a real test in the IEC listening room in November 2026
(see [History](#history)).

## Download the app (the easy way)

**[Download from the Releases page](https://github.com/MadsRudolph/listening-test-kit/releases/latest)**: one file per
computer, nothing else to install. It carries everything the control panel needs (Python, mpv, FFmpeg and the
MiniDSP tool), keeps your test in **Documents › Listening Test Kit**, and opens the panel in the browser.

| Computer | File | First start |
|---|---|---|
| **Windows** 10/11 | `…-windows-x64-setup.exe` | Run it. Windows may say *"Windows protected your PC"*: click **More info → Run anyway** (the app is not signed with a paid certificate). It installs for you only, no administrator rights, and adds a Start-menu entry. |
| **macOS** 15+ | `…-macos-arm64.dmg` (Apple silicon) or `…-macos-x86_64.dmg` (Intel) | Open the dmg and drag the app to Applications. The first time macOS says it cannot check the app: **System Settings → Privacy & Security → Open Anyway**. |
| **Linux** | `…-linux-x86_64.tar.gz` | Unpack it and run `ListeningTestKit`; it adds itself to the app launcher. |

The app opens a small window: **Open the control panel**, **Silent rehearsal** on or off (no sound, the MiniDSP only
simulated), **Open the folder** with your test file, and **Quit**. In the panel, **Choose the music folder** points it at
your tracks, and the Solo view takes the deployment's admin key. A portable Windows `.zip` (unzip and run) is on the
same page. The terminal way below does the same from the source.

## How it works, in three short animations

**One blind round.** The operator's panel knows which hidden condition is playing and sets it (here a MiniDSP does it
over USB; without one, the operator sets it by hand). The listener's phone only ever says "Sample 1, 2, 3".

![Animation: the operator panel shows Sample 1 = H, the MiniDSP output changes, the speaker plays, the phone shows only Sample 1 and a rating](docs/animations/blind-round.gif)

**Hidden orders.** Each session gets its own order, balanced so every condition is heard in every position equally
often. The kit makes the rows, or a group types its own.

![Animation: six sessions' orders of L, D and H, each condition twice in every position; session 7 starts again at row 1](docs/animations/hidden-orders.gif)

**From answers to a result.** Every listener is compared with themselves (the paired difference), then the mean and its
95 % interval tell whether the group heard a difference. Made-up numbers.

![Animation: six listeners' ratings for D and H, their differences on a number line, and the mean with a 95 % interval above zero](docs/animations/answers-to-result.gif)

MP4 versions for slides are next to the GIFs in [`docs/animations/`](docs/animations/), made with
[manim](https://www.manim.community) (`python docs/animations/render.py`).

## Guides

- **[Teacher guide](docs/teacher-guide.md)**: what the kit is, what a course needs (free), privacy, setting it up in 10 minutes.
- **[Group guide](docs/group-guide.md)**: describe your test in `test.json`: every field with examples, check and rehearse it.
- **[Operator guide](docs/operator-guide.md)**: the test day, solo rounds, results and troubleshooting.
- **[Control panel reference](control-panel/README.md)**: options, views, the MiniDSP automation in detail.
- **[One-page handout](docs/handout.html)** (print to A4) and the **[demo script](docs/demo-script.md)** for showing it.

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

## Quick start from the source (a silent rehearsal, no hardware, no accounts)

The [app](#download-the-app-the-easy-way) needs none of this. From the source the kit runs on **Windows, macOS and
Linux** too; every push is tested on all three (see Tests). On Windows type `py` where the
commands below say `python3` (in PowerShell or the Command Prompt); on macOS and Linux use `python3`.

```
git clone https://github.com/MadsRudolph/listening-test-kit
cd listening-test-kit
python3 -m kit setup-pc                                   # what this PC is missing, and the command to install it
python3 -m kit check test.json                            # the example test: a summary and OK
python3 -m kit panel --test                               # the operator panel, silent, at http://127.0.0.1:8771
```

The panel needs Python 3.9+, `mpv` and `ffmpeg`; nothing to `pip install`. `kit setup-pc` prints the install command
for the computer it runs on: `choco install -y mpv ffmpeg` on Windows ([Chocolatey](https://chocolatey.org/install)),
`brew install mpv ffmpeg` on macOS ([Homebrew](https://brew.sh)), the package manager's command on Linux. No git? Use
*Code → Download ZIP* on GitHub and unpack it. Streaming players (Spotify) can only be controlled on Linux; on Windows
and macOS the panel plays local files, which is what a blind test should use anyway. The rehearsal is silent: walk through a session in
the Steps view to see what the operator does. Music is not included, so the Tracks view marks the tracks as missing
until their files are in the library folder (`~/Music`, or set it in the Output view). Another test to try:
`--test-file examples/crossover-demo/test.json`.

## Run it for your course

**The easy way, no terminal:**

[![Deploy to Cloudflare](https://deploy.workers.cloudflare.com/button)](https://deploy.workers.cloudflare.com/?url=https://github.com/MadsRudolph/listening-test-kit)

1. Click the button. Sign in to Cloudflare (a free account is enough) and connect GitHub. Give the project a name of
   its own (an existing Worker with the same name would be replaced) and leave the build command empty.
2. Cloudflare copies the kit into your GitHub, creates the answers store and asks for an **admin key**: type a long
   random text and keep it (it opens your results page). Then it deploys and shows your address.
3. Describe your test: edit **`test.json`** in your copy on GitHub (it starts as the System D example). Every saved
   change rebuilds and redeploys by itself; a mistake in the file stops the build and the build log says what is wrong.
4. On the lab PC (Windows, macOS or Linux): install the [app](#download-the-app-the-easy-way) and start it. Click
   **Open the folder**, put your `test.json` there (or edit the one there) and set `"server"` to your address; paste
   the admin key in the panel's Solo view. From the source instead: `git clone` your copy, `python3 -m kit setup-pc`,
   put the admin key in `web/.admin-key` and start the panel with `python3 -m kit panel`.

**The terminal way** (Windows, macOS or Linux, with [Node](https://nodejs.org) 20+):

```
python3 -m kit setup-pc [--minidsp]                       # the lab PC: what is missing and how to install it
npx wrangler login                                        # once, with the course's Cloudflare account (free tier)
python3 -m kit deploy test.json --name our-test-2027 [--domain listening.example.org]
python3 -m kit panel --admin-key deployments/our-test-2027.admin-key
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

## The commands

| command | what it does |
|---|---|
| `python3 -m kit check test.json` | checks the test file; a summary, or every problem in plain words |
| `python3 -m kit build test.json [-o plan.json]` | the expanded plan: every page, sample and hidden order |
| `python3 -m kit sheets test.json -o sheets/` | the paper questionnaire and the operator sheet, printable to A4 |
| `python3 -m kit deploy test.json --name N` | puts the phone form and server on Cloudflare (`--dry-run` to only build) |
| `python3 -m kit results N -o results.csv` | downloads the answers |
| `python3 -m kit analyze test.json results.csv -o analysis/` | numbers, figures and a one-page report (needs matplotlib) |
| `python3 -m kit undeploy N` | removes a deployment, answers included |
| `python3 -m kit panel [--test]` | starts the operator panel (`--test`: silent rehearsal) |
| `python3 -m kit setup-pc [--minidsp]` | checks the lab PC; `--install-minidsp` downloads the MiniDSP tool |

The analysis reports, per question and hidden condition, the mean, sd and n; how often each condition was chosen; each
listener's paired difference to the design with a 95 % confidence interval; whether listeners rated a repeated
condition consistently; and a comparison by day. A setting that changed between test days (a condition's `history`) is
never pooled.

![Analysis figure: one line per listener against the real tweeter level](docs/screenshots/analysis-example.png)
*From `kit analyze` for the crossover demo, with made-up answers: each listener's ratings against the real setting
value, and the mean.*

## How it fits together

```
test.json ──kit check/build──► plan ─┬─► web/        Cloudflare Worker: phone form, tune page, results, solo rounds
                                     ├─► control-panel/  the operator's local panel (Python + one HTML page)
                                     └─► kit analyze / kit sheets
```

- `kit/` checks and expands the test file (`definition.py`), makes balanced orders (`orders.py`), and holds the
  question library, the analysis, the sheets and the deploy commands. Plain Python, no dependencies (the analysis uses
  matplotlib).
- `web/` is the server and the phone pages. The server reads the plan; the phone only ever gets a public version
  without the orders, the conditions or the test's title.
- `control-panel/` plays the music, runs the session script (`panel_steps.js`) and drives the optional MiniDSP.
- `examples/` has the System D test (with its crossover files and spoken cues) and a smaller crossover demo.

## Tests

```
python3 -m unittest discover -s tests -t .      # everything; the server tests need Node 20+,
npm install                                     # the browser tests also playwright-core and Chromium
```

GitHub Actions runs all of it on Windows, macOS and Linux for every push, plus a smoke test of the real panel with
the real mpv (`tools/ci/panel_smoke.py`: page, plan, loudness, play, stop, rehearsal switch).

The app is built by `.github/workflows/app.yml` (`app/build.py`: PyInstaller, then an installer, dmg or tar.gz) on
Windows, macOS (Apple silicon and Intel) and Linux. Each build is tested before it is packaged: every program it
carries is started once, and the same smoke test runs against the built app with mpv and FFmpeg removed from the
PATH, so it can only pass with its own. Pushing a tag such as `v1.0.0` publishes the downloads as a release.

The kit is tested against the test it was built for. Frozen copies of the original System D server, phone form and
panel live in `tests/legacy/`. Built from `examples/system-d/test.json`, the kit must give byte-identical results CSVs,
the same stored answers for the same taps on the phone, and, for every session and switch, the same tracks, voice
cues, MiniDSP gains and "Set done" prompts. With the private results of 18 and 26 Nov 2026 (`LISTENING_RESULTS_DIR`) it
must also decode all 97 recorded hidden conditions and reproduce every number of the original analysis.

## History

The kit grew out of Group 10's project in 34870 Electroacoustics at DTU (autumn 2026): a 2-way loudspeaker,
"System D". Its listening test ran in the IEC listening room on 18 and 26 November 2026 (groups of three listeners) and
27 November 2026 (a solo round driven from the phone, with the MiniDSP set over USB). That test is
`examples/system-d/test.json`. In the days after, the test-specific code became this kit; `docs/development-plan.md`
records how.

## Credits

- **[minidsp-rs](https://github.com/mrene/minidsp-rs)** by Mathieu Rene and contributors (Apache-2.0) is what makes the
  MiniDSP automation possible: the panel drives the MiniDSP 2x4 HD over USB through its `minidsp` command-line program,
  without the official miniDSP software. It is not copied into this repo: `kit setup-pc --install-minidsp` downloads the
  unmodified release from its GitHub page. Thank you!
- [mpv](https://mpv.io) plays the tracks; [FFmpeg](https://ffmpeg.org) measures loudness and cuts excerpts. The app
  carries their ready-made builds unmodified: mpv from the [mpv releases](https://github.com/mpv-player/mpv/releases)
  (Windows, macOS) and [pkgforge-dev/mpv-AppImage](https://github.com/pkgforge-dev/mpv-AppImage) (Linux); FFmpeg's
  LGPL builds from [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds) (Windows, Linux) and
  [ffmpeg.martin-riedl.de](https://ffmpeg.martin-riedl.de) (macOS). `THIRD-PARTY.txt` inside the app lists each file,
  where it came from, its checksum and its licence. The app also carries the minidsp-rs release, unmodified.
- The app is packed with [PyInstaller](https://pyinstaller.org) and, on Windows, [Inno Setup](https://jrsoftware.org/isinfo.php).
- The phone form and server run on [Cloudflare Workers](https://workers.cloudflare.com);
  [matplotlib](https://matplotlib.org) draws the analysis figures; [Playwright](https://playwright.dev) runs the browser
  tests; [manim](https://www.manim.community) made the animations.

## Licence

[MIT](LICENSE). Music is not included: bring your own files. minidsp-rs, used for the optional MiniDSP automation,
has its own licence (Apache-2.0). The programs the app carries keep their own licences: mpv GPL-2.0-or-later, FFmpeg
LGPL-2.1-or-later (their source code is linked from `THIRD-PARTY.txt`); they are separate programs the app starts.
