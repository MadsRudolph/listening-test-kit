# Listening-test kit

Run a blind loudspeaker listening test with a phone in every listener's hand: hidden, balanced sample orders,
an operator panel that says what to set and what to play, and results with the hidden conditions decoded.
It works with any loudspeaker and any amplifier or DSP: the operator changes the settings by hand. A MiniDSP
2x4 HD on USB can optionally take over the level changes, which also allows a listener to run a test alone.

> **Status: work in progress.** The code here runs a complete test, but it is still written for one test:
> the System D loudspeaker of Group 10 in DTU course 34870 Electroacoustics (autumn 2026). It was used in the
> IEC listening room on 18, 26 and 27 November 2026. Turning it into a kit that any group can configure with
> one file is the plan in [PRODUCT_PLAN.md](PRODUCT_PLAN.md).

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
python3 -m unittest discover -s tests -t .                    # 50 tests (incl. the server's, needs Node 20+)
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
automation, orders made by the kit) runs on the same code. The phone form and the panel still have the System D
test written in (phases 3–4).

Not in this repository: music (bring your own files), listeners' answers, and the spoken cue recordings
(`control-panel/cues/*.wav`; the panel runs without them).
