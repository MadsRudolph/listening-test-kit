# Control panel

A small local web app for the operator outside the listening room. It reads the test definition (`../test.json` by
default), plays the test tracks, walks through each session step by step with the hidden orders, and, optionally, sets a
MiniDSP 2x4 HD's output gains over USB. The [operator guide](../docs/operator-guide.md) describes the test day; this page
is the technical reference.

## Start it

```
python3 control_panel.py                      # ../test.json; opens http://127.0.0.1:8771
python3 control_panel.py --test               # silent rehearsal: audio to a null output, the MiniDSP is never contacted
```

| option | what it does |
|---|---|
| `--test-file FILE` | another test definition (any file `python3 -m kit check` accepts) |
| `--admin-key FILE` | the deployment's admin key (`kit deploy` writes `deployments/<name>.admin-key`; default `../web/.admin-key`) |
| `--test` | silent: local tracks play to a null output, MiniDSP commands are only logged. Spotify is **not** silenced |
| `--no-browser` | do not open the browser |
| `--port 9000` | another port (if 8771 is taken) |
| `--settings FILE` | another settings file (default `panel_settings.json` here; per PC, git-ignored) |

`LISTENING_BASE=http://localhost:8787` points the solo round at a local `wrangler dev` instead of the test's `server`.

Needs Python 3, `mpv`, `ffmpeg`/`ffprobe`, `pactl` (and `busctl` for Spotify and other players);
`python3 -m kit setup-pc` checks them. Only the Python standard library is used.

## The views

- **Setup:** the test's checklist (`setup` in the test file), with check-tone buttons (100 Hz, 325 Hz, 1 kHz at
  −12 dBFS, from `../check_tones/`) and a level-track button. Ticks are remembered in the browser.
- **Steps:** the session script. Session number, SET / PLAY / AFTER for every step, the timeline of the whole session,
  auto-run (rating prompt, countdown, next step; waits for **✓ Set done** before a change by hand), "Show all orders"
  (operator only). Parts that the test switches off (`"enabled": false`) get a switch in the header.
- **Solo:** start and end a solo round (needs automation); shows the code, the phone's connection and what plays.
- **Tracks:** per track: a local file or a stream, start, end, measured loudness; quick-play buttons for each blind
  part's sample. Changes here are per PC; *Reset to sheet* goes back to the test file's tracks.
- **Library**, **Players:** casual listening (local albums, Spotify and other players) between sessions.
- **Output:** the audio device, the library folder, the target loudness, and the MiniDSP automation switch.

The bottom bar shows what plays, the time left, Pause, **+15 s / +30 s** (this time only) and **Stop**. The sidebar
shows the output device (green = the test's `output_device`, amber = something else) and the "Do not change" list.

Keys: `1`–`9` play a track, a blind part's letter plays one of its samples, `Space`/`Esc` stop, `P` plays the step,
`N` goes to the next step. Keys are ignored while typing.

## Local files and streams

**Local files** (recommended): the panel cuts start and length itself, fades 0.5 s in and out, levels the excerpt to
**−23 LUFS** (EBU R128, measured with ffmpeg, cached in `loudness_cache.json`) and plays it **mono** (left = right), so
a DSP only needs one input. Paths are relative to the library folder (Output view): the first that exists of the
folder set there, `~/Music/Listening test`, `~/Music`.

**Spotify and other players** (over MPRIS): the panel starts the track, jumps to the start time (if the player allows
it) and pauses after the length. It cannot set the level, mono or fades: in Spotify use Normalize volume on, Crossfade
and Equalizer off, volume 100 %, and route both DSP inputs to the outputs (streams are stereo). Players always use the
system default output. Whenever the panel starts something, it pauses every other player. Controlling a streaming
player needs Linux (MPRIS); on Windows and macOS the panel plays local files only.

## MiniDSP 2x4 HD over USB (optional)

When the test file has `automation.minidsp_2x4hd`, the panel can set the output gains itself, using
[minidsp-rs](https://github.com/mrene/minidsp-rs) by Mathieu Rene and contributors (Apache-2.0), an open-source
command-line program; all credit for talking to the box over USB goes to that project. The official miniDSP software
is not needed. **It only sends the gains the test file uses** (the design and its conditions);
anything else is refused before a command is sent. Crossover, routing, PEQ, delay and presets are never touched, except
by the explicit *Load the test's filters* button.

### Install (once per PC)

```
python3 -m kit setup-pc --install-minidsp   # any OS (py on Windows): minidsp-rs v0.1.12 for this computer into .tools/bin
bash minidsp/setup_minidsp.sh --udev        # Linux only: USB permission rule (asks for sudo); then replug the MiniDSP
```

The download is the unmodified release from minidsp-rs's GitHub page (Windows x64, macOS Intel or Apple silicon,
Linux x64 or ARM). Windows and macOS need no permission rule. The hardware checks below were done on Linux; on Windows
and macOS the same commands apply (skip `lsusb`), but they have not been tried on the real box yet.

Then Output view → *Apply test gains automatically* → *Check connection* → *Set design now*.

### First hardware check (once, amplifier off)

1. `lsusb | grep 2752` shows `2752:0011 miniDSP miniDSP 2x4HD`.
2. `minidsp probe` lists the 2x4HD; `minidsp --usb 2752:0011` prints its status (read-only).
3. One safe gain by hand, e.g. `minidsp --usb 2752:0011 output 0 gain -- -5.8` (the `--` is needed for negative
   values). It finishes silently. minidsp-rs cannot read gains back, so the panel shows what it last **sent**.
4. In the panel: *Check connection*, *Set design now*, then play one blind sample in the Steps view: the note says
   "MiniDSP over USB: set to …".
5. Amplifier on, low: play a sample whose level differs from the design and listen for the change. End with
   *Set design now*.
6. *Load the test's filters* (optional, amp down): writes the test's crossover files (`filters`; each must have exactly
   `filter_biquads` biquads, which catches a filter pasted twice), bypasses crossover group 2, PEQ, FIR and compressor,
   sets invert off, delay 0, unmute, routes Inputs 1+2 to Outputs 1+2 and ends at the design. The coefficients are in
   the miniDSP sign convention and go to the box unchanged. Check by ear afterwards; the sample rate and saving a
   preset are not covered. If a command fails, the box is partly loaded: do not play.

**Proven on real hardware** (System D, 27 Nov 2026, minidsp-rs 0.1.12): the checks above passed with the udev rule
installed and no sudo; setting both outputs took 0.11–0.12 s (the solo round allows 2.5 s); the filter load worked and
was checked by ear; a complete solo round set all 13 gains without an error and played Part B in exactly the hidden
order. Not checked: whether the gains survive a power cycle (it does not matter: every step sends its gains).

### How it runs

- **Switch off** (default): nothing is sent; every change is by hand with **✓ Set done**.
- **Switch on:** every step that plays first sets both outputs, even if nothing changed, so jumping between steps never
  leaves a wrong level. Steps without music put the design back when opened. With Auto on, an automated change needs
  no **✓ Set done**.
- **If a gain cannot be set**, the error shows in red and the step **does not play**; auto-run stops. If Out 2 fails
  after Out 1, both are treated as unknown.
- **Troubleshooting:** "minidsp CLI not found": not on the PATH of the terminal that started the panel. "No device":
  cable, power, `lsusb | grep 2752`; only one program can hold the box (close the official plugin; do not run
  `minidspd`). Works only with sudo: the udev rule is missing, or the cable was not replugged.

## Solo round

One listener alone in the room drives the panel from the phone (for tests whose blind parts are all automated; parts
that need a hand are skipped). The panel polls the server every 0.7 s with the admin key. When a round starts, the server
draws a random order per solo-capable part; only the panel process gets it, never the page or the phone. Before every
play the panel sets both outputs and waits until 2.5 s have passed since the tap (`SoloLink.LEAD`), so a sample whose
level did not change starts exactly as late as one that did. An older tap that a newer one overtook is dropped. If the
panel restarts mid-round it re-attaches. The results page shows solo listeners as `<n>S` with their decoded order.

The **tune page** (`/tune`) lets a solo listener set the automated levels by hand while music plays (within the
settings' ranges, 0.1 dB steps) and save a pick, which the results list separately. After a blind sample the phone is
never told the level, and a tune play puts the design back first.

## Tests

```
python3 -m unittest discover -s tests        # the panel's own tests: MiniDSP control, solo round, step table
```

Every minidsp call is mocked; no network, no hardware. The kit's full test suite (`python3 -m unittest discover -s tests
-t .` in the kit's folder) runs these too.
