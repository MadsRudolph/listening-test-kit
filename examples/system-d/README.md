# Example: System D (34870, Group 10, November 2026)

The test this kit was built for, kept as a complete worked example. Group 10 ran it in DTU's IEC listening room on
18, 26 and 27 November 2026 with a 2-way loudspeaker (DALI Spektor 2 mid/tweeter, Scan-Speak 26W woofer in an 88 L vented
box) and a MiniDSP 2x4 HD crossover at 325 Hz.

| file | what |
|---|---|
| `test.json` | the test definition: Part A (four tracks, the design), Part B (woofer level, blind, D D L H, MiniDSP automation), Part C (tweeter series resistor Rp, blind, by hand, optional), Part D (vent, off by default) |
| `dsp/` | the crossover biquads the panel's *Load the test's filters* button writes (two per output) |
| `cues/` | the spoken announcements and rating prompts the panel plays |
| `results_template.csv` | the columns for typing in paper questionnaires (one row per answer) |

Part B's levels changed between test days (L −7.8 / H −3.8 dB until 26 Nov, −11.6 / 0 dB from 27 Nov). The definition
records that as each condition's `history`, so `kit analyze` keeps the two levels apart and plots each at its own value.

Print the sheets for this test: `python3 -m kit sheets examples/system-d/test.json -o sheets/`.
