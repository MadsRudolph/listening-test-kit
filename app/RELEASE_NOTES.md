The Listening Test Kit app: the control panel for a blind listening test, with everything it needs inside.
Nothing else to install: Python, mpv, FFmpeg and the MiniDSP tool (minidsp-rs) come with it.

**Which file**

- **Windows 10/11:** `…-windows-x64-setup.exe`. Run it. If Windows says *"Windows protected your PC"*, click
  **More info → Run anyway** (the app is not signed with a paid certificate). It installs for you only, no administrator
  rights, and adds *Listening Test Kit* to the Start menu. `…-windows-x64.zip` is the same app to unzip and run.
- **macOS 15 or newer:** `…-macos-arm64.dmg` for Apple silicon (M1 and later), `…-macos-x86_64.dmg` for Intel. Open
  it and drag the app to Applications. The first time, macOS says it cannot check the app: open **System Settings →
  Privacy & Security** and click **Open Anyway**.
- **Linux (x86-64):** `…-linux-x86_64.tar.gz`. Unpack it and run `ListeningTestKit`; it adds itself to the app launcher.

**First start**

The app makes the folder **Documents › Listening Test Kit** with your test file (`test.json`, the System D example
to begin with), opens the control panel in the browser, and shows a small window with *Open the control panel*,
*Silent rehearsal*, *Open the folder* and *Quit*. In the panel, click **Choose the music folder** and pick the folder
with your test tracks. For solo rounds, paste the deployment's admin key in the Solo view.

Updating: install the new version over the old one. Your test, settings and admin key stay in Documents.

`THIRD-PARTY.txt` inside the app lists the programs it carries, where each came from and its licence.
