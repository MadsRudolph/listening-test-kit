"""The app's small window (tkinter): the panel's address, open it again, silent rehearsal, the test folder, quit.

The control panel itself is the browser page; this window is only there so the app has something to click on
(and to close) like any other program. Closing it stops the panel and the player.
"""
import threading
import tkinter as tk
import webbrowser
from tkinter import font as tkfont, messagebox, ttk

BG, SURFACE, BORDER, TEXT, MUTED, ACCENT, WARN = '#0e0f11', '#16181b', '#31353b', '#e8e9eb', '#8b9099', '#2dd4bf', '#f5a524'


def make_window(cp, workspace, version):
    """Returns the `ui(url, panel)` callable control_panel.main runs on the main thread."""

    def ui(url, panel):
        root = tk.Tk()
        root.title('Listening Test Kit')
        root.configure(bg=BG)
        root.resizable(False, False)
        try:
            root.iconphoto(True, tk.PhotoImage(file=str(cp.HERE.parent / 'app' / 'icon.png')))
        except tk.TclError:
            pass
        quit_evt = threading.Event()
        cp.QUIT = quit_evt.set                                 # the page's Quit button closes this window too

        style = ttk.Style(root)
        try:
            style.theme_use('clam')                            # the one theme that takes colours on every OS
        except tk.TclError:
            pass
        style.configure('.', background=BG, foreground=TEXT)
        title_font = tkfont.nametofont('TkDefaultFont').copy()
        title_font.configure(size=15, weight='bold')
        style.configure('TFrame', background=BG)
        style.configure('TLabel', background=BG, foreground=TEXT)
        style.configure('Muted.TLabel', foreground=MUTED)
        style.configure('Title.TLabel', font=title_font)
        style.configure('TButton', background=SURFACE, foreground=TEXT, bordercolor=BORDER, focuscolor=SURFACE, padding=(12, 6))
        style.map('TButton', background=[('active', '#1f2226')])
        style.configure('Accent.TButton', background=ACCENT, foreground='#062a26', bordercolor=ACCENT)
        style.map('Accent.TButton', background=[('active', '#5eead4')])
        style.configure('TCheckbutton', background=BG, foreground=TEXT, indicatorbackground=SURFACE, indicatorforeground=ACCENT)
        style.map('TCheckbutton', background=[('active', BG)], foreground=[('active', TEXT)])

        f = ttk.Frame(root, padding=(22, 18, 22, 18))
        f.grid(sticky='nsew')
        ttk.Label(f, text='Listening Test Kit', style='Title.TLabel').grid(row=0, column=0, sticky='w')
        ttk.Label(f, text=f'v{version}', style='Muted.TLabel').grid(row=0, column=1, sticky='e')
        status = ttk.Label(f, text=f'● Running at {url}', foreground=ACCENT)
        status.grid(row=1, column=0, columnspan=2, sticky='w', pady=(6, 14))
        ttk.Button(f, text='Open the control panel', style='Accent.TButton',
                   command=lambda: webbrowser.open(url)).grid(row=2, column=0, columnspan=2, sticky='ew')

        silent = tk.BooleanVar(value=panel.null_audio)
        busy = {'on': False}

        def toggle():
            want = silent.get()
            busy['on'] = True

            def work():
                try:
                    panel.set_mode(want)
                finally:
                    busy['on'] = False
            threading.Thread(target=work, daemon=True).start()
        ttk.Checkbutton(f, text='Silent rehearsal (no sound, MiniDSP only simulated)', variable=silent,
                        command=toggle).grid(row=3, column=0, columnspan=2, sticky='w', pady=(14, 2))
        mode = ttk.Label(f, style='Muted.TLabel')
        mode.grid(row=4, column=0, columnspan=2, sticky='w')

        ttk.Label(f, text='Your test file and settings', style='Muted.TLabel').grid(row=5, column=0, columnspan=2, sticky='w', pady=(14, 0))
        ttk.Label(f, text=str(workspace), wraplength=380).grid(row=6, column=0, columnspan=2, sticky='w')
        row = ttk.Frame(f)
        row.grid(row=7, column=0, columnspan=2, sticky='ew', pady=(14, 0))
        ttk.Button(row, text='Open the folder', command=lambda: cp.open_folder(workspace)).pack(side='left')

        def ask_quit():
            if messagebox.askokcancel('Quit', 'Stop the control panel and the player?', parent=root):
                quit_evt.set()
        ttk.Button(row, text='Quit', command=ask_quit).pack(side='right')
        root.protocol('WM_DELETE_WINDOW', ask_quit)
        if root.tk.call('tk', 'windowingsystem') == 'aqua':    # macOS: the Dock icon reopens the page, ⌘Q quits
            root.createcommand('::tk::mac::ReopenApplication', lambda: webbrowser.open(url))
            root.createcommand('::tk::mac::Quit', ask_quit)

        def tick():
            if quit_evt.is_set():
                root.destroy()
                return
            if not busy['on']:
                silent.set(panel.null_audio)                   # the page's switch changes it too
            mode.configure(text='Nothing is heard: practise the procedure.' if panel.null_audio
                           else 'Real test: sound on, the MiniDSP is set over USB if the test says so.',
                           foreground=WARN if panel.null_audio else MUTED)
            status.configure(text=f'● Running at {url}' if panel.mpv.alive else '● Player starting …',
                             foreground=ACCENT if panel.mpv.alive else WARN)
            root.after(400, tick)
        tick()
        root.mainloop()

    return ui
