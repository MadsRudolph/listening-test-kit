# Listening-test kit

Run a blind loudspeaker listening test with a phone in every listener's hand, and nobody touching the
DSP between samples.

> **Status: work in progress.** The code here runs a complete test, but it is still written for one test:
> the System D loudspeaker of Group 10 in DTU course 34870 Electroacoustics (autumn 2026). It was used in the
> IEC listening room on 18, 26 and 27 November 2026. Turning it into a kit that any group can configure with
> one file is the plan in [PRODUCT_PLAN.md](PRODUCT_PLAN.md).

## What it does today

- **Control panel** (`control-panel/`): a small local web app on the PC outside the listening room. It plays the
  test tracks (local files levelled to −23 LUFS, or Spotify), walks the operator through each session step by
  step with balanced blind orders, and sets a **MiniDSP 2x4 HD** over USB (output gains and the crossover) with
  [minidsp-rs](https://github.com/mrene/minidsp-rs).
- **Phone form and server** (`web/`): a Cloudflare Worker. Listeners answer on their phones. The results page
  and CSV fill in the blind conditions. In a **solo round** one listener sits alone in the room and the
  phone drives the panel. The **tune page** lets that listener set the levels by ear and save a favourite setting.
- **Paper backup**: questionnaire and operator sheet (`*.tex`/`*.pdf`), check tones for a multimeter check of
  the DSP filters, `make_excerpts.py` to cut and level the excerpts.

## Try it (silent rehearsal, no hardware)

```
cd control-panel
python3 control_panel.py --test        # opens http://127.0.0.1:8771, plays to a null output
python3 -m unittest discover -s tests  # 57 tests, no network or hardware
```

Needs Python 3, `mpv`, `ffmpeg`. The full setup (MiniDSP, the phone server) is in
[control-panel/README.md](control-panel/README.md). The test it is written for is described in
[EXAMPLE_SYSTEM_D.md](EXAMPLE_SYSTEM_D.md).

Not in this repository: music (bring your own files), listeners' answers, and the spoken cue recordings
(`control-panel/cues/*.wav`; the panel runs without them).
