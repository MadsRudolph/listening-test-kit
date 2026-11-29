# Demo script (10 minutes: 5 of slides, 5 of live demo)

For showing the kit to teachers or a new course, in or near the listening room.

## The day before

- **A deployment of your own** with the System D example (or your own test): the Deploy button, or
  `python3 -m kit deploy test.json --name demo-<year>`. Set `"server"` in `test.json` to its address.
- **Music:** put the test's track files in the library folder and check the Tracks view (no red lines).
- **A few made-up answers** so the results page is not empty: fill in the phone form yourself two or three times
  with different session numbers.
- **Print** the handout (`docs/handout.html`) and one questionnaire and operator sheet (`kit sheets`).
- **Two phones** with the form's address open, and the laptop charged.

## The demo (5 minutes)

1. **The test file (1 min).** Open `test.json` and point at one blind part: its conditions and `samples`. Then make a
   mistake on purpose (a typo in a track id) and run `python3 -m kit check test.json`: the checker names it in plain
   words. Undo it.
2. **A session (2 min).** Start the panel. Hand a teacher a phone, session 1, a seat. In the Steps view, play the first
   blind sample: the phone shows "Part B · Sample 1" and nothing more; the panel shows the operator what to set. Open
   "Show all orders" to show the hidden order is only on the operator's screen. If there is a MiniDSP: the level changes
   by itself, and a solo round (Solo view, the code on the phone) shows a listener running it alone.
3. **The results (2 min).** Open `/results?key=…`: the answers with the conditions decoded. Then the analysis report
   (`kit analyze`, `report.html`): the paired difference to the design with its 95 % interval, and the repeat check.

## If something fails

| what | do |
|---|---|
| No sound | show the flow in silent mode (`--test`); the point is the operator's script, not the music |
| The phone cannot connect | show the screenshots in the README and the deck's "What people see" slide |
| The results page is empty | new answers take up to a minute to appear; reload, or show a saved `report.html` |

## Questions to expect

- *Does it work without the MiniDSP?* Yes: every change is then made by hand with "Set done"; the MiniDSP only automates.
- *What about students' data?* Anonymous (session and seat), in the course's own Cloudflare account, deletable.
- *Who maintains it?* MIT licence, plain Python and JavaScript, 80+ automated tests; it can live under a course
  GitHub organisation.
- *Can a group test something other than levels?* Anything it can change: a crossover preset, a resistor, a vent plug,
  a whole DSP preset. By hand, the panel tells the operator what to set.
