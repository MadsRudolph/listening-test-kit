# Group guide: describe your listening test

You describe your test in **one file, `test.json`**. The kit builds everything else from it: the phone form, the
hidden sample orders, the operator's step-by-step script, the results page and the analysis. You never edit HTML or code.

This guide takes about 30 minutes. At the end you have a test that passes `python3 -m kit check test.json` and runs in a
silent rehearsal on your laptop.

- [1. The idea in one minute](#1-the-idea-in-one-minute)
- [2. Start from the example](#2-start-from-the-example)
- [3. The file, section by section](#3-the-file-section-by-section)
- [4. Check it and rehearse it](#4-check-it-and-rehearse-it)
- [5. Common mistakes](#5-common-mistakes)
- [6. Reference: every field](#6-reference-every-field)

## 1. The idea in one minute

A listening test compares versions of your loudspeaker. The kit calls them **conditions**. Each condition is
**the design plus a few changes**, such as "woofer 3 dB louder" or "the other crossover preset".

- **Settings** are the things you change: a level, a resistor, a DSP preset, a vent plug.
- **The design** is the value of every setting in your finished loudspeaker.
- **A part** is one section of the test:
  - a **rate** part plays tracks with the loudspeaker as designed and asks how it sounds;
  - a **blind** part plays the same music several times, each time at a hidden condition, and listeners rate each sample
    without knowing which is which.
- **Orders**: in a blind part, each session hears the samples in a different order, so that "the first sample sounds
  best" does not bias the result. The kit makes balanced orders for you.

By default **the operator makes every change by hand**: the control panel says what to set before each sample and waits
for "✓ Set done". If your loudspeaker runs on a MiniDSP 2x4 HD, the panel can set its output gains by itself. That is
optional (see [automation](#automation-optional)).

## 2. Start from the example

**Your test is the file `test.json` at the top of the kit's folder.** The deploy button, the control panel and
`kit deploy` all use that file. It starts as a copy of the System D test that Group 10 ran in November 2026
(`examples/system-d/test.json` is the untouched original). Read it once: it has comments (lines that
start with `//`) on every section. A smaller example without a MiniDSP is
[`examples/crossover-demo/test.json`](../examples/crossover-demo/test.json). It compares two crossover types and three
tweeter levels, all by hand. It is the best starting point for most groups:

```
cp examples/crossover-demo/test.json test.json
```

Edit it on GitHub (if your course deployed with the button, every saved change goes live by itself) or on your laptop.

## 3. The file, section by section

### `test`: what it is

```jsonc
"test": { "title": "Bookshelf speaker, crossover test", "course": "34870 Electroacoustics", "group": "Group 7",
          "loudspeaker": "2-way, 6.5\" woofer, 1\" dome, active DSP crossover", "room": "IEC listening room" }
```

Only `title` is required. The operator's panel, the operator sheet, the results page and the report show these lines.
Listeners never see the title (the phone form and the paper questionnaire just say "Loudspeaker listening test"), so it
may say what you are testing.

### `settings` and `design`: what can change, and the loudspeaker as designed

```jsonc
"settings": {
  "crossover": { "label": "Crossover", "hint": "DSP preset" },
  "tweeter":   { "label": "Tweeter level", "hint": "DSP output 2 gain", "unit": "dB", "range": [-6, 6] }
},
"design": { "crossover": "LR4 at 2 kHz (preset 1)", "tweeter": 0 }
```

- Give each setting a short name (`tweeter`) and a `label` the operator reads ("Tweeter level"). The optional `hint`
  says where the setting is.
- A number needs a `unit`. `range` keeps every value within limits, both ends included (`[-6, 6]` allows −6 and +6);
  the checker refuses anything outside it. Set by hand, any number in the range is fine; set by the MiniDSP, values go in
  0.1 dB steps.
- Anything else is text the operator reads, like `"8.2 Ω"` or `"one vent open (160 mm), the other plugged"`.
- `design` gives **every** setting its value in the finished loudspeaker.

Listeners never see settings or conditions. The phone form only ever says "Part B · Sample 2".

### `sessions`: seats and timing

```jsonc
"sessions": {
  "seats": [ { "id": "L", "label": "Left" }, { "id": "M", "label": "Middle", "note": "on axis" }, { "id": "R", "label": "Right" } ],
  "rating_seconds": 40, "gap_seconds": 2, "solo": false
}
```

- Listeners in the room at the same time form a **session** and share its orders. Each listener picks their seat on the
  phone. Seat ids are one capital letter, and `S` is reserved (it marks solo listeners).
- `rating_seconds` is the time to rate after each excerpt; `gap_seconds` is the pause between two tracks of one sample.
- `solo: true` lets one listener run the test alone from their phone. It needs automation (see below).
- Defaults if you leave them out: `rating_seconds` 40, `gap_seconds` 2 (only used between two tracks of one sample),
  `solo` false.

### `tracks`: the music

```jsonc
"tracks": [
  { "id": "voice", "name": "Track 1", "about": "solo voice", "file": "excerpts/voice.flac", "start": 0,  "length": 60 },
  { "id": "band",  "name": "Track 2", "about": "full band",  "file": "excerpts/band.flac",  "start": 30, "length": 60 }
]
```

- `id` is how parts refer to the track: lower-case letters, digits and `_`.
- `name` is what listeners see; `about` helps them remember the track ("solo voice"). `title` (optional) is the song's
  full title, for the operator's Tracks view.
- Use a local `file` (recommended: the panel cuts, fades and levels it to −23 LUFS) or a `spotify` link
  (`"spotify:track:…"`; the panel can only start and stop it, not level it).
- `start` and `length` are in seconds. Excerpts of 45–90 s work well.
- A `file` path is relative to the **library folder on the lab PC** (set in the panel's Output view), not to the
  repository: music never goes into the repository. `kit check` cannot see the lab PC's files, so check the panel's
  Tracks view before the first session: a missing file shows in red. The panel cuts, fades and levels each excerpt
  itself, so full-length files are fine.

### `parts`: what the listeners do

A **rate** part plays each track at the design:

```jsonc
{ "id": "A", "kind": "rate", "title": "Part A",
  "intro": "Rate the loudspeaker as it is.",
  "tracks": ["voice", "band"],
  "questions": ["treble_amount", "clarity", "overall"] }
```

A **blind** part compares conditions:

```jsonc
{ "id": "C", "kind": "blind", "title": "Part C · tweeter level",
  "play": ["voice"],
  "questions": ["treble_amount", "overall"],
  "conditions": {
    "T0":  { "label": "the design" },
    "Tm2": { "label": "tweeter −2 dB", "set": { "tweeter": -2 } },
    "Tp2": { "label": "tweeter +2 dB", "set": { "tweeter": 2 } }
  },
  "samples": ["T0", "Tm2", "Tp2"],
  "final": "best",
  "comment": true }
```

- `play`: the track(s) every sample plays, in order.
- `conditions`: the design plus changes under `set`. A condition with no `set` is the design. Condition names are
  letters and digits, at most 12 (`D`, `R8`, `LR4`, `X350`). Only the operator and the results see them.
- `samples`: which condition each sample plays, here three samples. A condition may appear twice, for example
  `["D", "D", "L", "H"]`. Listeners then rate the design twice, and the results show whether they are consistent.
- `orders`: leave this out and the kit makes balanced orders. With all conditions different, it uses a Williams design:
  each condition comes in every position equally often and follows every other equally often. With repeats, it uses
  rotations. You can also type your own rows, as lists: `"orders": [["X250", "X350"], ["X350", "X250"]]`. When every
  condition name is one character, a row may be a string: `"orders": ["DLDH", "HDLD"]`. Each row must use exactly the
  conditions in `samples`.
- `final`: `"best"` asks "which sample did you like best?", `"preference"` asks "which did you prefer?" (use it for two
  samples), `"none"` asks nothing. The results count the choice for the chosen sample's condition, so with the design
  played twice, either of its two samples counts for the design.
- `questions: []` puts the part on the operator's script but not on the form: the samples play, nobody rates them.
- `comment: true` adds an optional comment box to every sample (there is no single box per part).
- `title` is for the operator and the results only. Listeners see "Part C · Sample 2". An `intro` gives the part an
  opening page.

Part ids are one capital letter, and the parts run in the order you list them.

### Questions

Pick questions by id; the wording and scales are fixed, so results stay comparable between groups and years:

| id | asks | scale |
|---|---|---|
| `bass_amount` | Bass amount | far too little … just right … far too much (−2 … +2) |
| `bass_quality` | Bass quality | 1 boomy, muddy … 5 tight, clean |
| `natural` | Midrange: voices and instruments sound natural | 1 not at all … 5 completely |
| `treble_amount` | Treble amount | −2 … +2 |
| `treble_smooth` | Treble smoothness | 1 harsh, sharp "s" sounds … 5 smooth |
| `clarity` | Clarity | 1 muffled, blurred … 5 clear, detailed |
| `overall` | Overall sound quality | 0 as bad as you can imagine … 10 as good as you can imagine |

Asked once per listener (`listener_questions`):

| id | asks |
|---|---|
| `hearing` | Do you have any known hearing problems? No / Yes, and if yes: which? |
| `experience` | Listening experience: none / I play music / I work with audio or study acoustics |
| `group_member` | Have you worked on this loudspeaker? No / Yes |

Asked at the end (`closing_questions`): `last_change`, "If you could change one thing about how this loudspeaker
sounds, what would it be?" (free text). These are the only ones; you cannot add your own listener or closing questions.

Your own rating question goes under `"questions"` at the top level. `values` are whole numbers, `labels` has one label
per value (so the same length), and `lo` / `hi` (optional) describe the two ends. `kind` is optional: `"amount"` marks a
too-little … too-much scale whose middle value is "just right" (the analysis draws that line), anything else is a plain
scale. Any length works, e.g. a 1–7 scale:

```jsonc
"questions": {
  "stereo_width": { "title": "Stereo width", "scale": { "kind": "q15", "values": [1, 2, 3, 4, 5],
                    "labels": ["1", "2", "3", "4", "5"], "lo": "1 narrow", "hi": "5 wide" } }
}
```

### Automation (optional)

Only if your loudspeaker runs on a **MiniDSP 2x4 HD** connected to the lab PC over USB:

```jsonc
"automation": {
  "minidsp_2x4hd": {
    "outputs": { "woofer": 0, "midtw": 1 },
    "filters": { "0": "dsp/woofer.txt", "1": "dsp/midtw.txt" },
    "filter_biquads": 2
  }
}
```

- `outputs`: which gain settings the MiniDSP sets: output 0 is Out 1, output 1 is Out 2. The settings need `"unit": "dB"`
  and a `range` that does not go above 0 dB. Values go in 0.1 dB steps.
- With every change of a blind part automated, the panel sets the levels itself and the part can run in a **solo
  round**. A part that still needs a hand outside the room cannot run solo; mark it `"optional": true`.
- `filters` (optional): the crossover files the panel's "Load filters" button writes, relative to `test.json`.
  `filter_biquads` is how many biquads each file must contain, which catches a filter pasted twice.

### Optional extras

| field | what |
|---|---|
| `"server"` | your phone form's address (the deploy step tells you). The panel shows it and uses it for solo rounds |
| `"output_device"` | your audio interface's name, e.g. `"Schiit Modi"`. The panel warns when sound goes elsewhere |
| `"cues"` | a folder of spoken cues (`a1.wav` "Part A, track one", `ra1.wav` "please rate", `end.wav` …). Missing files are skipped |
| `"setup"` | the panel's Setup checklist: `[{ "id": "chain", "what": "one line", "how": "details", "tool": "tones" }]` |
| `"do_not_change"` | the panel's "Do not change during the test" list |

## 4. Check it and rehearse it

```
python3 -m kit check test.json
```

The output is either a summary and `OK`, or a list of plain problems to fix. In the summary, "by hand: X350, X500" lists
the conditions that change something by hand; going back to the design between samples is a change by hand too, and
the panel tells the operator about it at every sample. When you edit on GitHub with the deploy button, a broken file stops the build, and the build log shows
this same list.

Then rehearse silently on your laptop. Nothing is heard and nothing is sent to a MiniDSP. With the
[app](https://github.com/MadsRudolph/listening-test-kit/releases/latest): put your `test.json` in
Documents › Listening Test Kit (the app's **Open the folder** button), start the app and tick **Silent rehearsal**.
From the source:

```
python3 -m kit panel --test                                  # uses test.json (py on Windows)
python3 -m kit panel --test --test-file path/to/other.json  # any other test file
```

Go through one session in the Steps view. The SET row tells you what you will change before each sample. If it
looks wrong, fix `test.json` and restart the panel.

Two more commands help: `python3 -m kit sheets test.json -o sheets/` writes the paper questionnaire and the operator
sheet (open them in a browser to see your test as the listeners and the operator will), and
`python3 -m kit build test.json` prints the full expanded plan, including the orders the kit made.

## 5. Common mistakes

| the checker says | means |
|---|---|
| `track "x" in "play" is not in "tracks"` | a typo in a track id |
| `order row 3 (DLLH) is not a reordering of the samples (D D L H)` | your own `orders` row has the wrong conditions; leave `orders` out to get balanced ones |
| `"design" has no value for "vent"` | every setting needs a design value |
| `woofer 3 dB is outside its range -18..0` | widen the `range`, or reconsider the level |
| `"solo": true needs every change done by automation` | a by-hand change needs someone outside the room |
| `part C: solo rounds skip it …, so it must be "optional": true` | in a test with solo rounds, a by-hand part must be optional |
| `is not valid JSON … at line 12` | usually a missing comma or an extra one before `}` |

## 6. Reference: every field

Required: `kit` (always `1`), `test.title`, `design`, `sessions.seats`, `tracks`, `parts`. Everything else is optional.

| where | field | type | meaning |
|---|---|---|---|
| top | `test` | object | `title` (required), `course`, `group`, `loudspeaker`, `room` |
| top | `settings` | object | name → `{label, hint?, unit?, range?}` |
| top | `design` | object | setting → value, for every setting |
| top | `automation` | object | `{minidsp_2x4hd: {outputs, filters?, filter_biquads?}}` |
| top | `sessions` | object | `seats` [`{id, label, note?}`], `rating_seconds`, `gap_seconds`, `solo` |
| top | `tracks` | list | `{id, name, about?, title?, file or spotify, start, length}` |
| top | `questions` | object | your own rating questions (see above) |
| top | `listener_questions`, `closing_questions` | list | from the library |
| top | `parts` | list | see below |
| top | `server`, `output_device`, `cues`, `setup`, `do_not_change` | | see Optional extras |
| part | `id`, `kind` | | one capital letter; `"rate"` or `"blind"` |
| part | `title`, `intro` | text | operator/results title; listener intro |
| part | `questions` | list | question ids |
| part | `enabled` | true/false | `false`: off by default, the operator can switch it on in the panel |
| part | `optional` | true/false | listeners are asked whether it is run for them |
| part | `solo` | true/false/`"optional"` | whether a solo round runs it (default: automatically decided) |
| part | `auto` | true/false | `false`: the panel never starts its samples by itself (e.g. listeners must step out) |
| part | `operator_note` | text | what the operator reads at each sample; `{value}` becomes the value to set |
| rate | `tracks`, `note` | | the tracks; `note: true` adds "Anything that stood out?" |
| blind | `play`, `conditions`, `samples` | | see above |
| blind | `sample_ids` | list | names instead of 1, 2, 3, e.g. `["X", "Y"]` |
| blind | `orders`, `final`, `comment` | | see above |
| condition | `label`, `set` | | the label the operator and the results show; the changes |
| condition | `history` | list | `[{until: "YYYY-MM-DD", set, label?}]`: what it was before a change, so results from different days are never mixed |
