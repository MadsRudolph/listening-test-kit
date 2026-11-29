# Operator guide: the test day

You sit outside the listening room with the lab PC. The control panel tells you, step by step, what to set, what to play
and what comes next. The listeners answer on their phones (or on the printed questionnaire).

- [Before the first session](#before-the-first-session)
- [Running a session](#running-a-session)
- [A solo round](#a-solo-round-one-listener-nobody-outside)
- [After the sessions](#after-the-sessions)
- [Troubleshooting](#troubleshooting)

## Before the first session

1. **Start the panel:** double-click the **Listening Test Kit** app. It opens the panel in the browser at
   http://127.0.0.1:8771 and shows a small window; untick **Silent rehearsal** there (or in the panel's sidebar) for
   the real test, and **Quit** stops everything. From the source instead: `python3 -m kit panel` in the kit's folder
   (`py -m kit panel` on Windows; leave the terminal open, Ctrl+C stops it; `--test` for the silent rehearsal).
2. **Output view:** the panel output and the system output must be the test's audio interface. A green dot in the
   sidebar means it is; amber means the sound goes somewhere else. If the test uses MiniDSP automation, tick
   *Apply test gains automatically*, then *Check connection* and *Set design now*.
3. **Tracks view:** every track shows its file, start, end and loudness. A red line means the file is missing: click
   **Choose the music folder** (Setup view) or set the library folder in the Output view.
4. **Setup view:** work through the checklist. The ticks are remembered in this browser.
5. **Set the level once** with the level track, at the reference seat. Tape the volume knob and never touch it again.
6. **Print** the operator sheet and a few paper questionnaires as a backup:
   `python3 -m kit sheets test.json -o sheets/`, then open the files in a browser and print them.

## Running a session

1. **Steps view → Session number.** Listeners in the room at the same time share a session number; each one picks
   their seat on the phone. The session number decides the hidden orders. Never tell the listeners which condition
   plays: the orders are only on your screen ("Show all orders").
2. Each step has three rows:
   - **SET:** what to change before this step, with the value. "No change" means leave everything. If the MiniDSP does
     it, the note says "MiniDSP over USB: set to …".
   - **PLAY:** the big button (or the `P` key) plays the step's tracks.
   - **AFTER:** what happens next.
3. **Auto** (on by default): after each excerpt a voice asks for the rating, a countdown runs, and the next step starts
   by itself. When the next step needs a change by hand, auto-run waits: make the change, then click **✓ Set done**.
   *Cancel auto* stops it; *Go now* skips the countdown.
4. **Keys:** `1`–`9` play a track, `Space` or `Esc` stops, `P` plays the step, `N` goes to the next step.
5. At **Finish**, check that the design is back, collect any paper sheets, and press **Next session**.

Rules that keep the test blind and fair: change one thing at a time; never talk to the listeners about the samples; do
not change the volume; if something goes wrong in a sample, stop it and replay it, and write it down.

## A solo round (one listener, nobody outside)

Only for tests with MiniDSP automation. The listener sits alone in the room and the phone drives the panel.

1. The PC must stay awake (no suspend or screen lock, charger in) and online.
2. **Solo view → Start solo round.** A 4-digit code appears. The server draws a fresh random order that only the panel
   knows.
3. In the room, on the phone: the test's address → "Solo: my phone runs the PC" → the code. Each listening page starts
   its excerpt by itself. Every sample starts 2.5 s after the tap, whether or not a level changed, so the timing gives
   nothing away.
4. After sending, the listener can open the **tune page** (linked on the last page) and set the levels by ear. That part
   is not blind and comes after the rated parts.

Parts that need a change by hand are skipped in a solo round.

## After the sessions

```
python3 -m kit results <deployment name> -o results.csv     # or: Download CSV on the results page
python3 -m kit analyze test.json results.csv -o analysis/
```

`analysis/report.html` has the figures and every number: means per condition, the paired difference to the design for
each listener with a 95 % confidence interval, and how consistent the listeners were. New answers can take up to a
minute to appear in the results.

Paper sheets: type them into a CSV with the same columns as the results page's CSV (an example:
`examples/system-d/results_template.csv`); take each sample's condition from the operator sheet, using the session's
row. Analyse that file the same way.

## Troubleshooting

| what you see | what to do |
|---|---|
| Sidebar: amber dot, "Not the …" | the system output is another device. Output view, or the system's sound settings |
| A track row says "File not found" | the library folder is wrong or the USB stick is not mounted: Output view → Library folder |
| "Port 8771 is busy" | the panel is already running; open http://127.0.0.1:8771 |
| "MiniDSP not set: …", the step does not play | USB cable, power, `lsusb \| grep 2752`; or untick *Apply test gains automatically* and set the level by hand |
| A Spotify row says "did not seek" | Spotify ignored the start time; that excerpt starts at 0:00. Prefer local files |
| The phone says "The PC is not answering" | the panel is not running, or the PC is offline or asleep |
| The results page is empty right after a session | wait a minute and reload |
| "Player restarting" | the player crashed and restarts by itself; replay the step |
