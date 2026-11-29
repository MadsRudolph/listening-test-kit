"""Short explainer animations for the README and the pitch, made with manim (https://www.manim.community).

    python docs/animations/render.py            # all three, as MP4 and GIF into docs/animations/

The numbers are real where they come from the kit (System D's gains, the order rows `kit` makes for L, D, H) and
made up where they would be answers (scene 3 says so on screen). Plain text only: no LaTeX needed.
"""
from manim import (DOWN, LEFT, ORIGIN, RIGHT, UP, Arc, Create, FadeIn, FadeOut, GrowFromCenter, Indicate, Line,
                   LaggedStart, Rectangle, RoundedRectangle, Scene, Square, SurroundingRectangle, Text, Transform,
                   VGroup, Write, Circle, Dot, Arrow, config, rate_functions)

BG, SURFACE, BORDER = '#0e0f11', '#16181b', '#31353b'
TEXT, MUTED, ACCENT = '#e8e9eb', '#8b9099', '#2dd4bf'
COND = {'L': '#f5a524', 'D': ACCENT, 'H': '#a78bfa'}
GAIN = {'L': '−11.6', 'D': '−5.8', 'H': '0.0'}                  # System D: MiniDSP Out 1 (woofer), dB
LABEL = {'L': 'bass −5.8 dB', 'D': 'the design', 'H': 'bass +5.8 dB'}
FONT = 'Noto Sans'
config.background_color = BG


def T(s, size=24, color=TEXT, **kw):
    return Text(s, font=FONT, font_size=size, color=color, **kw)


def card(w, h, title=None):
    box = RoundedRectangle(width=w, height=h, corner_radius=0.18, stroke_color=BORDER, stroke_width=2,
                           fill_color=SURFACE, fill_opacity=1)
    if title is None:
        return VGroup(box)
    t = T(title, 18, MUTED).next_to(box.get_top(), DOWN, buff=0.18)
    return VGroup(box, t)


class BlindRound(Scene):
    """The operator sees the hidden condition, the MiniDSP sets it, the phone only says "Sample n"."""

    def construct(self):
        order = ['H', 'L', 'D']                                   # session 3's row for L, D, H (kit's Williams design)
        title = T('One blind round', 30).to_edge(UP, buff=0.35)
        sub = T('Part B: how much bass? Session 3', 20, MUTED).next_to(title, DOWN, buff=0.12)

        laptop = card(4.2, 2.6, 'CONTROL PANEL (operator)').move_to(LEFT * 4.6 + DOWN * 0.35)
        op_line = T('Press play for Sample 1', 22).move_to(laptop[0].get_center() + UP * 0.15)
        op_note = T(' ', 18, MUTED).next_to(op_line, DOWN, buff=0.22)

        dsp = card(2.0, 1.3, 'MINIDSP').move_to(LEFT * 0.9 + DOWN * 0.35)
        dsp_val = T('Out 1  −5.8 dB', 19).move_to(dsp[0].get_center() + DOWN * 0.15)
        spk_box = RoundedRectangle(width=1.0, height=1.6, corner_radius=0.1, stroke_color=BORDER, fill_color=SURFACE,
                                   fill_opacity=1).move_to(RIGHT * 1.3 + DOWN * 0.35)
        spk = VGroup(spk_box, Circle(0.16, color=MUTED).move_to(spk_box.get_center() + UP * 0.45),
                     Circle(0.34, color=MUTED).move_to(spk_box.get_center() + DOWN * 0.2))

        phone_box = RoundedRectangle(width=2.1, height=3.7, corner_radius=0.3, stroke_color=BORDER, stroke_width=3,
                                     fill_color=SURFACE, fill_opacity=1).move_to(RIGHT * 4.9 + DOWN * 0.35)
        ph_head = T('PHONE (listener)', 14, MUTED).next_to(phone_box.get_top(), DOWN, buff=0.2)
        ph_title = T('Part B', 22).move_to(phone_box.get_center() + UP * 0.75)
        ph_sample = T('Sample 1', 26, ACCENT).next_to(ph_title, DOWN, buff=0.15)
        dots = VGroup(*[Circle(0.075, color=MUTED, stroke_width=2) for _ in range(10)]).arrange(RIGHT, buff=0.06)
        dots.move_to(phone_box.get_center() + DOWN * 0.55)
        scale = VGroup(T('1', 12, MUTED).next_to(dots[0], DOWN, buff=0.08), T('10', 12, MUTED).next_to(dots[-1], DOWN, buff=0.08))
        ph_q = T('Bass amount?', 15, MUTED).next_to(dots, UP, buff=0.15)

        a1 = Arrow(laptop[0].get_right(), dsp[0].get_left(), buff=0.1, color=BORDER, stroke_width=3)
        usb = T('USB', 14, MUTED).next_to(a1.get_center(), UP, buff=0.05)
        a2 = Arrow(dsp[0].get_right(), spk_box.get_left(), buff=0.1, color=BORDER, stroke_width=3)

        self.play(FadeIn(title), FadeIn(sub))
        self.play(LaggedStart(FadeIn(laptop), FadeIn(op_line), FadeIn(dsp), FadeIn(dsp_val), FadeIn(spk),
                              FadeIn(phone_box), FadeIn(ph_head), lag_ratio=0.15), run_time=1.5)
        self.play(Create(a1), FadeIn(usb), Create(a2), FadeIn(ph_title), FadeIn(ph_sample), FadeIn(ph_q), FadeIn(dots), FadeIn(scale))

        ratings = {'H': 8, 'L': 4, 'D': 7}
        for i, c in enumerate(order, start=1):
            new_line = T(f'Sample {i}  =  {c}', 26, COND[c]).move_to(op_line)
            new_note = VGroup(T(LABEL[c], 17, MUTED), T('hidden from the listener', 17, MUTED)).arrange(DOWN, buff=0.1)
            new_note.next_to(new_line, DOWN, buff=0.2)
            new_val = T(f'Out 1  {GAIN[c]} dB', 19, COND[c]).move_to(dsp_val)
            self.play(Transform(op_line, new_line), Transform(op_note, new_note), run_time=0.7)
            self.play(Transform(dsp_val, new_val), Indicate(dsp[0], color=COND[c], scale_factor=1.04), run_time=0.7)
            waves = VGroup(*[Arc(radius=0.85 + 0.38 * k, angle=1.1, start_angle=-0.55, color=COND[c], stroke_width=4,
                                 arc_center=spk_box.get_center()) for k in range(3)])
            self.play(LaggedStart(*[Create(w) for w in waves], lag_ratio=0.3), run_time=0.9)
            self.play(Transform(ph_sample, T(f'Sample {i}', 26, ACCENT).move_to(ph_sample)), run_time=0.3)
            fill = dots[ratings[c] - 1].copy().set_fill(ACCENT, 1).set_stroke(ACCENT)
            self.play(FadeIn(fill, scale=1.6), FadeOut(waves), run_time=0.6)
            self.wait(0.3)
            if i < len(order):
                self.play(FadeOut(fill), run_time=0.25)
        cap = T('The phone only says "Sample 1, 2, 3". Which is which stays on the operator\'s screen.', 20, TEXT)
        cap.to_edge(DOWN, buff=0.3)
        self.play(Write(cap), run_time=1.2)
        self.wait(2.2)


class HiddenOrders(Scene):
    """The order rows for L, D, H: every condition in every position equally often; session 7 starts over."""

    def construct(self):
        from_kit = [['L', 'D', 'H'], ['D', 'H', 'L'], ['H', 'L', 'D'], ['H', 'D', 'L'], ['L', 'H', 'D'], ['D', 'L', 'H']]
        title = T('Hidden orders, balanced over the sessions', 30).to_edge(UP, buff=0.35)
        self.play(FadeIn(title))
        size, gap = 0.62, 0.12
        x0, y0 = -0.9, 1.75
        heads = VGroup(*[T(f'Sample {j + 1}', 17, MUTED).move_to([x0 + j * (size + gap) * 1.6, y0 + 0.6, 0]) for j in range(3)])
        cells, rows = [], VGroup()
        for i, r in enumerate(from_kit):
            y = y0 - i * (size + gap)
            lab = T(f'Session {i + 1}', 18, MUTED).move_to([x0 - 2.0, y, 0])
            row = VGroup(lab)
            cr = []
            for j, c in enumerate(r):
                sq = Square(size, stroke_width=0, fill_color=COND[c], fill_opacity=0.9).move_to([x0 + j * (size + gap) * 1.6, y, 0])
                tx = T(c, 22, BG, weight='BOLD').move_to(sq)
                cr.append(VGroup(sq, tx))
                row.add(cr[-1])
            cells.append(cr)
            rows.add(row)
        legend = VGroup(*[VGroup(Square(0.28, stroke_width=0, fill_color=COND[c], fill_opacity=0.9),
                                 T(f'{c}  {LABEL[c]}', 17)).arrange(RIGHT, buff=0.15) for c in 'LDH'])
        legend.arrange(DOWN, aligned_edge=LEFT, buff=0.22).move_to(RIGHT * 4.3 + UP * 1.3)
        self.play(FadeIn(heads), FadeIn(legend))
        self.play(LaggedStart(*[FadeIn(r, shift=RIGHT * 0.2) for r in rows], lag_ratio=0.25), run_time=2.2)

        note = T('', 18)
        for j in range(3):
            box = SurroundingRectangle(VGroup(*[cells[i][j] for i in range(6)]), color=TEXT, buff=0.08, corner_radius=0.1)
            new = T(f'Sample {j + 1}: L twice, D twice, H twice', 19).move_to(RIGHT * 4.3 + DOWN * 0.6)
            self.play(Create(box), Transform(note, new) if j else FadeIn(new), run_time=0.6)
            if not j:
                note = new
            self.wait(0.5)
            self.play(FadeOut(box), run_time=0.3)
        pairs = [(i, j) for i in range(6) for j in range(2) if from_kit[i][j] == 'L' and from_kit[i][j + 1] == 'D']
        arcs = VGroup(*[Arrow(cells[i][j].get_right(), cells[i][j + 1].get_left(), buff=0.02, color=TEXT, stroke_width=4,
                              max_tip_length_to_length_ratio=0.5) for i, j in pairs])
        new = T('...and every condition comes right\nafter every other one equally often', 19).move_to(RIGHT * 4.3 + DOWN * 0.6)
        self.play(Transform(note, new), LaggedStart(*[GrowFromCenter(a) for a in arcs], lag_ratio=0.3), run_time=1.2)
        self.wait(1.2)
        self.play(FadeOut(arcs))
        s7 = T('Session 7', 18, ACCENT).move_to(rows[0][0])
        hl = SurroundingRectangle(rows[0], color=ACCENT, buff=0.08, corner_radius=0.1)
        new = T('Session 7 uses row 1 again', 19, ACCENT).move_to(RIGHT * 4.3 + DOWN * 0.6)
        self.play(Create(hl), Transform(note, new))
        self.play(Transform(rows[0][0], s7))
        self.wait(0.8)
        cap = T('kit makes these rows for you (a Williams design), or you type your own in test.json.', 19)
        cap.to_edge(DOWN, buff=0.3)
        self.play(Write(cap), run_time=1.2)
        self.wait(2.2)


class AnswersToResult(Scene):
    """Six listeners' D and H ratings -> paired differences -> mean and 95 % interval."""

    def construct(self):
        d = [6, 7, 5, 8, 6, 7]                                    # made-up answers
        h = [7, 8, 5, 9, 8, 7]
        diffs = [b - a for a, b in zip(d, h)]
        n = len(diffs)
        mean = sum(diffs) / n
        sd = (sum((x - mean) ** 2 for x in diffs) / (n - 1)) ** 0.5
        half = 2.571 * sd / n ** 0.5                              # t(0.975, 5)
        lo, hi = mean - half, mean + half

        title = T('From answers to a result', 30).to_edge(UP, buff=0.35)
        sub = T('made-up numbers, six listeners', 18, MUTED).next_to(title, DOWN, buff=0.1)
        self.play(FadeIn(title), FadeIn(sub))

        # left: ratings 1..10, D and H columns
        bottom, top = -2.6, 1.6
        y_of = lambda v: bottom + (v - 1) / 9 * (top - bottom)
        xD, xH = -5.0, -2.6
        axis = Line([-5.9, bottom, 0], [-5.9, top, 0], color=BORDER, stroke_width=2)
        ticks = VGroup(*[T(str(v), 14, MUTED).move_to([-6.2, y_of(v), 0]) for v in (1, 5, 10)])
        hd = VGroup(T('D', 22, COND['D']).move_to([xD, top + 0.4, 0]), T('H', 22, COND['H']).move_to([xH, top + 0.4, 0]))
        ylab = T('bass rating', 14, MUTED).rotate(1.5708).move_to([-6.6, (top + bottom) / 2, 0])
        self.play(Create(axis), FadeIn(ticks), FadeIn(hd), FadeIn(ylab))
        jit = [-0.3, -0.18, -0.06, 0.06, 0.18, 0.3]
        pairs = VGroup()
        for k in range(n):
            a = Dot([xD + jit[k], y_of(d[k]), 0], radius=0.07, color=COND['D'])
            b = Dot([xH + jit[k], y_of(h[k]), 0], radius=0.07, color=COND['H'])
            ln = Line(a.get_center(), b.get_center(), color=MUTED, stroke_width=2)
            pairs.add(VGroup(ln, a, b))
        self.play(LaggedStart(*[FadeIn(p) for p in pairs], lag_ratio=0.2), run_time=1.8)
        say = T('Each listener is compared with themselves', 19).move_to([3.1, 1.95, 0])
        self.play(FadeIn(say))

        # right: H - D number line from -2 to +3
        lx0, lx1, ly = 0.2, 6.0, -1.3
        x_of = lambda v: lx0 + (v + 2) / 5 * (lx1 - lx0)
        nl = Line([lx0, ly, 0], [lx1, ly, 0], color=BORDER, stroke_width=2)
        nt = VGroup(*[VGroup(Line([x_of(v), ly - 0.08, 0], [x_of(v), ly + 0.08, 0], color=BORDER),
                             T(f'{v:+d}' if v else '0', 14, MUTED).move_to([x_of(v), ly - 0.32, 0])) for v in range(-2, 4)])
        zero = Line([x_of(0), ly - 0.1, 0], [x_of(0), ly + 1.3, 0], color=BORDER, stroke_width=2).set_opacity(0.7)
        nlab = T('H − D, per listener', 16, MUTED).move_to([(lx0 + lx1) / 2, ly - 0.7, 0])
        self.play(Create(nl), FadeIn(nt), FadeIn(zero), FadeIn(nlab))
        stack = {}
        moves = []
        for k, v in enumerate(diffs):
            stack[v] = stack.get(v, 0) + 1
            target = Dot([x_of(v), ly + 0.2 + 0.2 * (stack[v] - 1), 0], radius=0.08, color=TEXT)
            moves.append(Transform(pairs[k].copy(), target))
        self.play(LaggedStart(*moves, lag_ratio=0.2), run_time=2.2)

        ci_y = ly + 1.95
        bar = Line([x_of(lo), ci_y, 0], [x_of(hi), ci_y, 0], color=ACCENT, stroke_width=6)
        caps = VGroup(*[Line([x_of(v), ci_y - 0.14, 0], [x_of(v), ci_y + 0.14, 0], color=ACCENT, stroke_width=6) for v in (lo, hi)])
        m = Dot([x_of(mean), ci_y, 0], radius=0.12, color=ACCENT)
        lab = T(f'mean {mean:+.2f},  95 % interval {lo:+.2f} to {hi:+.2f}', 19, ACCENT).move_to([3.1, ci_y + 0.5, 0])
        self.play(GrowFromCenter(bar), FadeIn(caps), FadeIn(m, scale=1.5), run_time=1.0)
        self.play(FadeIn(lab))
        self.wait(0.6)
        verdict = T('The interval is above 0: these listeners heard more bass in H.', 18).move_to([3.1, ly - 1.15, 0])
        self.play(FadeIn(verdict))
        cap = T('kit analyze does this for every question and condition, and checks the repeated sample.', 19)
        cap.to_edge(DOWN, buff=0.3)
        self.play(Write(cap), run_time=1.2)
        self.wait(2.4)
