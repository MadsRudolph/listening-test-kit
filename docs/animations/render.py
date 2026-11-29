"""Render the animations to MP4 (for slides) and GIF (for the README) in this folder.

    pip install manim            # once; needs FFmpeg (and Cairo/Pango on Linux, see manim's install guide)
    python docs/animations/render.py [Scene ...]
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCENES = {'BlindRound': 'blind-round', 'HiddenOrders': 'hidden-orders', 'AnswersToResult': 'answers-to-result'}


def main(names):
    media = Path(tempfile.mkdtemp())
    for scene in names or SCENES:
        out = SCENES[scene]
        subprocess.run([sys.executable, '-m', 'manim', '-qm', '--media_dir', str(media), '-o', out,
                        str(HERE / 'scenes.py'), scene], check=True)
        mp4 = next(media.rglob(f'{out}.mp4'))
        shutil.copy(mp4, HERE / f'{out}.mp4')
        gif = HERE / f'{out}.gif'                              # 800 px wide, 12 fps, one palette: small enough for GitHub
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(mp4), '-vf',
                        'fps=12,scale=800:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64[p];[b][p]paletteuse=dither=none',
                        str(gif)], check=True)
        print(f'{out}: {(HERE / f"{out}.mp4").stat().st_size // 1024} kB mp4, {gif.stat().st_size // 1024} kB gif')


if __name__ == '__main__':
    main(sys.argv[1:])
