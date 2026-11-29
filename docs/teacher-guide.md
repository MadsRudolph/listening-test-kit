# Teacher guide

The listening-test kit lets every group run a **blind listening test** of its own loudspeaker, with phones instead of
paper, balanced hidden orders, and an analysis at the end. It was built for and used in 34870 Electroacoustics (DTU,
autumn 2026): Group 10 ran its System D test with it in the IEC listening room on 18, 26 and 27 November 2026.

## What groups get

- **One file per test.** A group describes its loudspeaker's settings, the versions it wants to compare, the music and
  the questions in `test.json`. The kit checks the file and explains every mistake in plain words. See the
  [group guide](group-guide.md).
- **A phone form** for the listeners, and a results page with the hidden conditions already decoded.
- **A control panel** for the operator outside the room: what to set, what to play, when to rate. It works with any
  amplifier or DSP. Changes are made by hand, or by a MiniDSP 2x4 HD over USB if the group has one. See the
  [operator guide](operator-guide.md).
- **An analysis** (`kit analyze`): figures and a one-page report with means, paired differences and confidence
  intervals, ready for a report appendix.
- **Paper backup**: the questionnaire and the operator sheet, printed from the same file.

## What the course needs

| | |
|---|---|
| A Cloudflare account | free plan. It holds the phone form and the answers. 100,000 requests a day is far more than a test day uses |
| A GitHub account | to hold the course's copy of the kit (private if you like) |
| A lab PC | a Windows, macOS or Linux PC near the listening room with the [app](https://github.com/MadsRudolph/listening-test-kit/releases/latest) installed (one download, nothing else needed; from the source: Python 3, mpv and ffmpeg, and `python3 -m kit setup-pc` says what is missing) |
| Optional | a MiniDSP 2x4 HD on USB, for automatic level changes and solo rounds |

There are no licence costs and no servers to maintain.

## Setting it up for a course (about 10 minutes)

1. On the kit's GitHub page, click **Deploy to Cloudflare**. Sign in, connect GitHub, give the deployment a name of
   its own, and type an admin key (a long random text; it opens the results). Cloudflare copies the kit into your
   GitHub, creates the answer store and deploys. It shows the address.
2. **One deployment per test**: each group presses the button with its own name. The results page reads every stored
   answer with the current `test.json`, so a group that changes its parts after collecting answers should first download
   its results (or start a new deployment).
3. Groups edit `test.json` in their copy on GitHub. Each saved change redeploys within a minute, and a broken file
   stops the build with a plain message in the build log.
4. At the end of the course, download the results and delete the deployment (`python3 -m kit undeploy <name>`, or
   delete the Worker and its KV store in the Cloudflare dashboard).

## Privacy and data

- Answers are **anonymous**: a session number and a seat, plus the listener's hearing note and experience. No names, no
  student numbers, no accounts for listeners.
- Answers are stored only in **the course's own Cloudflare account** (Workers KV), and only someone with the admin key
  can read them. Deleting the deployment deletes them.
- The phone never receives the hidden orders or the settings. Listeners cannot find out which version they hear.

## Why it is good teaching material

- Students have to **define their design**: every setting and its value, which becomes the reference.
- They have to decide **what to compare and why**: a hypothesis per blind part.
- They see **blinding and order balancing** in practice, and why a repeated condition tests listener consistency.
- The analysis gives **effect sizes with uncertainty**, not just averages.
- Results from different years stay comparable, because the questions and scales are fixed.
