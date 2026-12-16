#!/usr/bin/env python3
"""Turn a markup file into a handwritten PDF. See references/markup.md for the markup.

build.py notes.txt "Output.pdf" [--layout board|page] [--hand FILE.json|builtin] [--paper black|white]
         [--lines none|ruled|grid|dots] [--size N] [--messy 0.5] [--seed N]

board (default): a square charcoal page split into two columns of numbered problems.
With no --hand it uses assets/my_hand.json when that exists, otherwise the built-in handwriting.
page: ordinary Letter pages, for study notes.
"""
import argparse, ast, math, os, random, re, shlex, sys
from collections import namedtuple
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont as RLFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hand import Hand, ASSETS, ALIAS
from mathbox import Typesetter, Box

DARK = dict(bg='#302f30', ink='#ffffff', label='#ffffff', dim='#c9c9c4', green='#7cc234', red='#ff6b6b', blue='#5aa9ff', orange='#ffb454', yellow='#f7e14a', rule='#454445')
WHITE = dict(bg='#fdfdf8', ink='#1d2f6b', label='#2a3a7a', dim='#3a4a80', green='#3f8f1f', red='#b03030', blue='#1769c7', orange='#b8650a', yellow='#ffe14d', rule='#d5dcec')


class Pen:
    """Everything that puts ink on the page. Coordinates are layout units, y up."""
    def __init__(s, c, hand, col, width): s.c, s.hand, s.rng, s.col, s.width = c, hand, hand.rng, col, width

    def path(s, q, closed=False, soft=False):
        """Smooth curve through points; sharp turns stay sharp."""
        p = s.c.beginPath(); n = len(q); p.moveTo(*q[0])
        def tan(i, side):
            if not closed and i in (0, n - 1): return None
            a, b, c = q[i - 1], q[i], q[(i + 1) % n]; u, v = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1]); lu, lv = math.hypot(*u) or 1e-6, math.hypot(*v) or 1e-6
            if (u[0] * v[0] + u[1] * v[1]) / lu / lv < (-.5 if soft else .25): return None
            t = (u[0] / lu + v[0] / lv, u[1] / lu + v[1] / lv); l = math.hypot(*t) or 1e-6; return (t[0] / l, t[1] / l)
        for i in range(n if closed else n - 1):
            a, b = q[i], q[(i + 1) % n]; L = math.hypot(b[0] - a[0], b[1] - a[1]) / 3; d = ((b[0] - a[0]) / 3, (b[1] - a[1]) / 3)
            t, w = tan(i, 1), tan((i + 1) % n, 0)
            p.curveTo(*((a[0] + t[0] * L, a[1] + t[1] * L) if t else (a[0] + d[0], a[1] + d[1])), *((b[0] - w[0] * L, b[1] - w[1] * L) if w else (b[0] - d[0], b[1] - d[1])), *b)
        return p

    def stroke(s, q, color='ink', w=1, raw=False, soft=False):
        if s.width and not raw: w = s.width
        s.c.setStrokeColor(s.col[color]); s.c.setLineWidth(w); s.c.setLineCap(1); s.c.setLineJoin(1); s.c.drawPath(s.path(q, soft=soft), stroke=1, fill=0)

    def glyph(s, g, X, Y, size, color):
        for q in g.get('strokes', ()): s.stroke([(X + x * size, Y + y * size) for x, y in q], color, size * .06)
        if 'ops' in g:
            p = s.c.beginPath(); f = lambda q: (X + q[0] * size, Y + q[1] * size)
            for o in g['ops']:
                if o[0] == 'M': p.moveTo(*f(o[1]))
                elif o[0] == 'L': p.lineTo(*f(o[1]))
                elif o[0] == 'C': p.curveTo(*f(o[1]), *f(o[2]), *f(o[3]))
                else: p.close()
            s.c.setFillColor(s.col[color]); s.c.setStrokeColor(s.col[color]); s.c.setLineWidth(g['bold'] * size); s.c.drawPath(p, stroke=1, fill=1, fillMode=1)

    def line(s, x0, y0, x1, y1, color='ink', w=1, wob=1.0, dash=False, raw=False):
        L = math.hypot(x1 - x0, y1 - y0); n = max(2, min(7, int(L / 40) + 2)); a = min(.9, L * .012) * wob
        nx, ny = (-(y1 - y0) / (L or 1), (x1 - x0) / (L or 1)); q = []
        for i in range(n + 1):
            t = i / n; o = s.rng.uniform(-a, a); q.append((x0 + (x1 - x0) * t + nx * o, y0 + (y1 - y0) * t + ny * o))
        if dash:
            m = max(2, int(L / 7))
            for i in range(m): t, u = i / m, (i + .55) / m; s.stroke([(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t), (x0 + (x1 - x0) * u, y0 + (y1 - y0) * u)], color, w, raw)
        else: s.stroke(q, color, w, raw)

    def arrow(s, x0, y0, x1, y1, color='ink', w=1, head=5):
        s.line(x0, y0, x1, y1, color, w); a = math.atan2(y1 - y0, x1 - x0)
        for d in (2.6, -2.55): s.stroke([(x1 + head * math.cos(a + d), y1 + head * math.sin(a + d)), (x1, y1)], color, w)

    def oval(s, x, y, w, h, color='ink', lw=1, fill=False, raw=False):
        r = s.rng; a0 = r.uniform(1.7, 2.3); n = 16; over = r.uniform(.15, .4) if not raw else r.uniform(-.25, .3); k = r.uniform(-.03, .03) * (1 + 2 * raw); q = []
        for i in range(n + 1):
            t = i / n; a = a0 + t * (2 * math.pi + over); e = 1 + k * math.sin(2 * a) + ((.035 + .06 * raw) * (t - .5))
            q.append((x + w / 2 + w / 2 * e * math.cos(a), y + h / 2 + h / 2 * e * math.sin(a)))
        if fill: s.tint(lambda: s.c.drawPath(s.path(q[:-1], True), stroke=0, fill=1), color)
        s.stroke(q, color, lw, raw)

    def box(s, x, y, w, h, color='ink', lw=1, fill=False):
        """Boxed the way people do it by hand: down the left, round the corners, not quite closed."""
        r = s.rng; R = min(w, h) * r.uniform(.18, .3); j = lambda a=1.2: r.uniform(-a, a); X, Y = x + w, y + h
        q = [(x + j(), Y - R * r.uniform(.1, .7)), (x + j(.6), y + h * .5), (x + j(.6), y + R), (x + R * .35, y + R * .3), (x + R, y + j(.6)), (x + w * .5, y + j(.8)), (X - R, y + j(.6)), (X - R * .3, y + R * .35), (X + j(.6), y + R), (X + j(.8), y + h * .55),
             (X + j(.6), Y - R), (X - R * .35, Y - R * .3), (X - R, Y + j(.6)), (x + w * .5, Y + j(.9)), (x + R * r.uniform(-.2, .9), Y + j())]
        if fill: s.tint(lambda: s.c.drawPath(s.path(q, True), stroke=0, fill=1), color)
        s.stroke(q, color, lw)

    def tint(s, f, color, a=.13): s.c.saveState(); s.c.setFillColor(s.col[color]); s.c.setFillAlpha(a); f(); s.c.restoreState()

    def hidden(s, txt, x, y, w, size):
        """Invisible text under the ink, so the PDF can be searched."""
        runs = []
        for ch in txt:
            f = next((n for n in ('PPL', 'PPM') if ord(ch) in pdfmetrics.getFont(n).face.charToGlyph), None)
            if f: runs[-1][1].append(ch) if runs and runs[-1][0] == f else runs.append((f, [ch]))
        tot = sum(pdfmetrics.stringWidth(''.join(r), f, size) for f, r in runs)
        if not tot: return
        t = s.c.beginText(x, y); t.setTextRenderMode(3); t.setHorizScale(100 * w / tot)
        for f, r in runs: t.setFont(f, size); t.textOut(''.join(r))
        s.c.drawText(t)


# ---------------------------------------------------------------- sketches and plots
SAFE = {k: getattr(math, k) for k in 'sin cos tan exp sqrt log log10 pi e sinh cosh tanh atan asin acos floor'.split()}; SAFE.update(abs=abs, min=min, max=max, ln=math.log)
def func(src):
    tree = ast.parse(src.replace('^', '**'), mode='eval')
    for n in ast.walk(tree):
        if not isinstance(n, (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name, ast.Load, ast.Constant, ast.operator, ast.unaryop)) or isinstance(n, ast.Name) and n.id not in SAFE and n.id not in 'xt': raise SystemExit(f'Not allowed in func: {src}')
    code = compile(tree, 'func', 'eval'); return lambda x: eval(code, {'__builtins__': {}}, dict(SAFE, x=x, t=x))

COLORS = ('green', 'red', 'blue', 'orange', 'yellow', 'dim')
def words(l):
    w = shlex.split(l.replace('\\', '\\\\')); col = 'ink'; flags = set()
    for k in list(w[1:]):
        if k in COLORS: col = k; w.remove(k)
        elif k in ('dashed', 'fill', 'cw', 'ccw', 'left', 'right', 'up', 'down', 'center', 'tail'): flags.add(k); w.remove(k)
    return w, col, flags
def nums(a): return [float(v) for v in a]
def pts(a): return [tuple(map(float, q.split(','))) for q in a]

def sketch(ts, lines, W, H, fs):
    pen = ts.pen
    def text(X, Y, t, col='ink', al='center', size=None):
        b = ts.group(t, size or fs, col); b.draw(X - b.w * {'left': 0, 'center': .5, 'right': 1}[al], Y - (b.h - b.d) / 2)
    def zig(x0, y0, x1, y1, shape):
        L = math.hypot(x1 - x0, y1 - y0); u = ((x1 - x0) / L, (y1 - y0) / L); n = (-u[1], u[0]); return [(x0 + u[0] * a * L + n[0] * b, y0 + u[1] * a * L + n[1] * b) for a, b in shape]
    def draw(X, Y):
        def S(p): return (X + p[0], Y + p[1])
        for l in lines:
            w, col, fl = words(l); k, a = w[0], w[1:]; D = 'dashed' in fl; lab = a[-1] if a and not re.fullmatch(r'[-\d.,]+', a[-1]) else None
            if k in ('line', 'arrow', 'dim', 'spring', 'resistor', 'damper', 'inductor', 'capacitor', 'source'):
                x0, y0, x1, y1 = nums(a[:4]); L = math.hypot(x1 - x0, y1 - y0) or 1; n = (-(y1 - y0) / L, (x1 - x0) / L); (A, B), (C, E) = S((x0, y0)), S((x1, y1))
                if n[1] < 0 or (n[1] == 0 and n[0] < 0): n = (-n[0], -n[1])
                if k == 'line': pen.line(A, B, C, E, col, 1, .5, D)
                elif k == 'arrow': pen.arrow(A, B, C, E, col, 1)
                elif k == 'dim':
                    pen.arrow((A + C) / 2, (B + E) / 2, C, E, col, 1, 4); pen.arrow((A + C) / 2, (B + E) / 2, A, B, col, 1, 4)
                    for x, y in ((A, B), (C, E)): pen.line(x - n[0] * 4, y - n[1] * 4, x + n[0] * 4, y + n[1] * 4, col)
                elif k in ('spring', 'resistor'): m = 7 if k == 'spring' else 5; pen.stroke(zig(A, B, C, E, [(0, 0), (.2, 0)] + [(.2 + .6 * (i + .5) / m, 6 * (-1) ** i) for i in range(m)] + [(.8, 0), (1, 0)]), col)
                elif k == 'inductor':
                    for p, q in ((0, .2), (.8, 1)): pen.stroke(zig(A, B, C, E, [(p, 0), (q, 0)]), col)
                    for i in range(4): pen.stroke(zig(A, B, C, E, [(.2 + .15 * (i + .5 - .5 * math.cos(math.pi * t / 6)), L * .09 * math.sin(math.pi * t / 6)) for t in range(7)]), col)
                elif k in ('capacitor', 'damper'):
                    g = 3 / L
                    sh = [[(0, 0), (.5 - g, 0)], [(.5 - g, -8), (.5 - g, 8)], [(.5 + g, -8), (.5 + g, 8)], [(.5 + g, 0), (1, 0)]] if k == 'capacitor' else [[(0, 0), (.35, 0)], [(.65, 8), (.35, 8)], [(.35, 8), (.35, -8)], [(.35, -8), (.65, -8)], [(.52, -5), (.52, 5)], [(.52, 0), (1, 0)]]
                    for q in sh: pen.stroke(zig(A, B, C, E, q), col)
                elif k == 'source':
                    r = min(11, L * .3); cx, cy = (A + C) / 2, (B + E) / 2; pen.stroke(zig(A, B, C, E, [(0, 0), (.5 - r / L, 0)]), col); pen.stroke(zig(A, B, C, E, [(.5 + r / L, 0), (1, 0)]), col); pen.oval(cx - r, cy - r, 2 * r, 2 * r, col)
                    for s_, t in ((-.45, '+'), (.45, '-')): text(cx + (C - A) / L * r * s_, cy + (E - B) / L * r * s_, t, col, size=fs * .7)
                if lab:
                    if k == 'arrow':
                        b = ts.group(lab, fs, col); e = ((C - A) / L, (E - B) / L); o = abs(e[0]) * b.w / 2 + abs(e[1]) * (b.h + b.d) / 2 + 4
                        if 'tail' in fl: text(A - e[0] * o, B - e[1] * o, lab, col)
                        else: text(C + e[0] * o, E + e[1] * o, lab, col)
                    else: o = {'line': 8, 'dim': 9}.get(k, 18); text((A + C) / 2 + n[0] * o, (B + E) / 2 + n[1] * o, lab, col)
            elif k == 'rect':
                x, y, w_, h = nums(a[:4]); x, y = S((x, y))
                if 'fill' in fl: pen.tint(lambda: pen.c.rect(x, y, w_, h, stroke=0, fill=1), col)
                for p in ((x, y, x + w_, y), (x + w_, y, x + w_, y + h), (x + w_, y + h, x, y + h), (x, y + h, x, y)): pen.line(*p, col, 1, .4, D)
                if lab: text(x + w_ / 2, y + h / 2, lab, col)
            elif k == 'circle':
                x, y, r = nums(a[:3]); x, y = S((x, y)); pen.oval(x - r, y - r, 2 * r, 2 * r, col, 1, 'fill' in fl)
                if lab: text(x, y, lab, col)
            elif k in ('arc', 'moment'):
                x, y, r = nums(a[:3]); x, y = S((x, y)); a0, a1 = nums(a[3:5]) if k == 'arc' else ((150, -120) if 'cw' in fl else (30, 300))
                q = [(x + r * math.cos(math.radians(a0 + (a1 - a0) * i / 12)), y + r * math.sin(math.radians(a0 + (a1 - a0) * i / 12))) for i in range(13)]; pen.stroke(q, col)
                if k == 'moment':
                    t = math.atan2(q[-1][1] - q[-2][1], q[-1][0] - q[-2][0])
                    for d in (2.5, -2.5): pen.stroke([(q[-1][0] + 5 * math.cos(t + d), q[-1][1] + 5 * math.sin(t + d)), q[-1]], col)
                if lab: m = math.radians((a0 + a1) / 2); o = r + 5 + abs(math.cos(m)) * ts.group(lab, fs, col).w / 2 + abs(math.sin(m)) * fs * .4; text(x + o * math.cos(m), y + o * math.sin(m), lab, col)
            elif k in ('curve', 'poly'):
                q = [S(p) for p in pts(v for v in a if ',' in v)]
                if k == 'curve': pen.stroke(q, col, soft=True)
                else:
                    for p, r in zip(q, q[1:]): pen.line(*p, *r, col, 1, .5, D)
            elif k == 'text': x, y = S(nums(a[:2])); text(x, y, a[2], col, 'left' if 'left' in fl else 'right' if 'right' in fl else 'center')
            elif k == 'dot':
                x, y = S(nums(a[:2])); pen.c.setFillColor(pen.col[col]); pen.c.circle(x, y, 1.7, stroke=0, fill=1)
                if lab: text(x + fs * .55, y + fs * .55, lab, col)
            elif k in ('pin', 'roller'):
                x, y = S(nums(a[:2])); b = [(x, y), (x - 8, y - 13), (x + 8, y - 13), (x, y)]
                if k == 'pin': [pen.line(*p, *q, col, 1, .4) for p, q in zip(b, b[1:])]; y -= 13
                else: pen.oval(x - 5.5, y - 11, 11, 11, col); y -= 12
                pen.line(x - 13, y, x + 13, y, col); [pen.line(x - 10 + i * 6, y, x - 14 + i * 6, y - 5, col) for i in range(4)]
            elif k == 'fixed':
                x, y, h = nums(a[:3]); x, y = S((x, y)); pen.line(x, y - h / 2, x, y + h / 2, col); d = 5 if 'right' in fl else -5
                [pen.line(x, y - h / 2 + i * 6 + 2, x + d, y - h / 2 + i * 6 - 2, col) for i in range(int(h / 6) + 1)]
            elif k == 'load':
                x0, x1, y, h = nums(a[:4]); x0, y = S((x0, y)); x1 = X + x1; n = max(2, int((x1 - x0) / 18)); pen.line(x0, y + h, x1, y + h, col)
                [pen.arrow(x0 + (x1 - x0) * i / n, y + h, x0 + (x1 - x0) * i / n, y + 1, col, 1, 4) for i in range(n + 1)]
                if lab: text((x0 + x1) / 2, y + h + fs * .6, lab, col)
            else: raise SystemExit(f'Unknown sketch command: {l}')
    return Box(W, H, 0, draw, '')

def plot(ts, lines, W, H, fs):
    ax = {'x': [0, 1, 1, ''], 'y': [0, 1, 1, '']}; curves = []; fs = fs * .85
    for l in lines:
        w, col, fl = words(l)
        if w[0] in 'xy': ax[w[0]] = [*nums(w[1:4]), w[4] if len(w) > 4 else '']
        elif w[0] == 'func':
            a, b = ax['x'][:2]; r = w[2:]
            if 'from' in r: i = r.index('from'); a, b = float(r[i + 1]), float(r[i + 3]); del r[i:i + 4]
            f = func(w[1]); curves.append(([(a + (b - a) * i / 90, f(a + (b - a) * i / 90)) for i in range(91)], col, r[0] if r else None, 'dashed' in fl, 0))
        elif w[0] in ('data', 'points', 'stem'): q = pts(v for v in w[1:] if re.fullmatch(r'[-+\d.e]+,[-+\d.e]+', v)); curves.append((q, col, w[-1] if ',' not in w[-1] else None, 'dashed' in fl, w[0]))
        elif w[0] == 'hline': v = float(w[1]); curves.append(([(ax['x'][0], v), (ax['x'][1], v)], col, w[2] if len(w) > 2 else None, 'dashed' in fl, 'data'))
        else: raise SystemExit(f'Unknown plot command: {l}')
    pen = ts.pen; L, B = fs * 2.6 + (fs if ax['y'][3] else 0), fs * 1.5 + (fs * 1.1 if ax['x'][3] else 0); w, h = W - L - fs, H - B - fs * .6
    tick = lambda v: ('%g' % round(v, 6))
    def draw(X, Y):
        (x0, x1, dx, xl), (y0, y1, dy, yl) = ax['x'], ax['y']; ox, oy = X + L, Y + B; P = lambda p: (ox + (p[0] - x0) / (x1 - x0) * w, oy + (p[1] - y0) / (y1 - y0) * h)
        pen.line(ox, oy + h + fs * .4, ox, oy, 'ink', 1, .4); pen.line(ox, oy, ox + w + fs * .4, oy, 'ink', 1, .4)
        v = x0
        while v <= x1 + 1e-9:
            a, b = P((v, y0)); pen.line(a, b - 2, a, b + 2, 'ink'); t = ts.group(tick(v), fs * .85, 'ink'); t.draw(a - t.w / 2, b - fs * .95); v += dx
        v = y0
        while v <= y1 + 1e-9:
            a, b = P((x0, v)); pen.line(a - 2, b, a + 2, b, 'ink'); t = ts.group(tick(v), fs * .85, 'ink'); t.draw(a - t.w - 5, b - t.h / 2); v += dy
        if xl: t = ts.group(xl, fs, 'ink'); t.draw(ox + (w - t.w) / 2, Y + fs * .2)
        if yl: t = ts.group(yl, fs, 'ink'); pen.c.saveState(); pen.c.translate(X + fs * .8, oy + (h - t.w) / 2); pen.c.rotate(90); t.draw(0, 0); pen.c.restoreState()
        for q, col, lab, D, kind in curves:
            q = [P(p) for p in q]
            if kind in ('points', 'stem'):
                for x, y in q:
                    pen.c.setFillColor(pen.col[col]); pen.c.circle(x, y, 1.8, stroke=0, fill=1)
                    if kind == 'stem': pen.line(x, oy, x, y, col, 1, .3)
            elif kind == 'data' or D:
                if D and kind != 'data': q = q[::3]
                [pen.line(*a, *b, col, 1, .3, D) if kind == 'data' else pen.stroke([a, ((a[0] * .45 + b[0] * .55), (a[1] * .45 + b[1] * .55))], col) for a, b in zip(q, q[1:])]
            else: pen.stroke(q, col)
        yy = oy + h + fs * .1; named = [c for c in curves if c[2]]
        if named:
            t = [ts.group(c[2], fs, c[1]) for c in named]; x = ox + w - max(b.w for b in t); below = [p for c in curves for p in map(P, c[0]) if p[0] > x - 22]
            top = max([p[1] for p in below] or [oy]); bot = min([p[1] for p in below] or [oy + h]); n = len(t) * fs * 1.15
            yy = oy + h if oy + h - top > n else (bot - fs * .3 if bot - oy > n + 4 else oy + h)
            for b, c in zip(t, named): yy -= fs * 1.1; pen.line(x - 18, yy + fs * .2, x - 5, yy + fs * .2, c[1], 1, .3, c[3]); b.draw(x, yy)
    return Box(W, H, 0, draw, '')


# ---------------------------------------------------------------- blocks -> rows
Row = namedtuple('Row', 'h d gap draw keep w')   # draw(x, baseline)

def read(path):
    """File -> [(number, heading, [blocks])], title, subtitle"""
    title = sub = ''; probs = [['', '', []]]; L = open(path, encoding='utf8').read().split('\n'); i = 0
    while i < len(L):
        l = re.sub(r'==(?=\S)(.+?)==', lambda m: '**' + m[1].replace('**', '') + '**', L[i].rstrip()); t = l.strip(); cur = probs[-1][2]; i += 1
        if not t: cur.append(('space',)); continue
        if t.startswith('```'):
            w = t[3:].split(); body = []
            if not w or w[0] not in ('sketch', 'plot'): raise SystemExit(f'Line {i}: ``` must start a sketch or plot block')
            while i < len(L) and not L[i].strip().startswith('```'):
                if L[i].strip(): body.append(L[i].strip())
                i += 1
            if i == len(L): raise SystemExit(f'Line {i}: {w[0]} block is never closed with ```')
            i += 1; n = [float(v) for v in w[1:] if re.fullmatch(r'[\d.]+', v)] or [220, 120]; cur.append((w[0], body, n[0], n[1], 'right' in w))
        elif t.startswith('## '):
            m = re.match(r'(?:(?:Problem|Question|Q|Exercise)\s*)?#?(\d+[a-z]?)\s*[.:)]?\s*(.*)', t[3:], re.I); probs.append([m[1], m[2], []] if m else ['', t[3:], []])
        elif t.startswith('### '): cur.append(('label', t[4:]))
        elif t.startswith('# '): title = title or t[2:]
        elif t.startswith('!> '): cur.append(('note', t[3:]))
        elif t.startswith('> '): sub = t[2:]
        elif re.fullmatch(r'-{3,}', t): cur.append(('rule',))
        elif t.startswith('|') and t.endswith('|') and len(t) > 1:
            q = [c.strip() for c in re.split(r'(?<!\\)\|', t)[1:-1]]
            if all(re.fullmatch(r':?-+:?', c) for c in q): continue
            q = [c.replace('\\|', '|') for c in q]
            if cur and cur[-1][0] == 'table': cur[-1][1].append(q)
            else: cur.append(('table', [q]))
        else:
            m = re.match(r'(\(?(?:[a-z]|[ivx]{1,4}|\d{1,2}[a-z]?)\)|\d{1,2}[a-z]\.)(?:\s+(.*)|$)', t); ind = (len(l) - len(l.lstrip().expandtabs(4))) // 2
            if m: cur.append(('part', m[1], m[2] or ''))
            elif re.match(r'[-•] ', t): cur.append(('bullet', t[2:], ind))
            else: cur.append(('line', t, ind))
    return [p for p in probs if p[0] or p[1] or any(b[0] != 'space' for b in p[2])], title, sub


class Layout:
    wide = 0
    def __init__(s, ts, board): s.ts, s.pen, s.rng, s.board = ts, ts.pen, ts.rng, board

    def wrap(s, items, width):
        """Break boxes into lines at spaces; a line with math breaks after a comma, or inside a chain of = signs."""
        math_line = any(b.txt in ('=', '≈', '⇒') for b in items)
        out, cur, w = [], [], 0; words = []
        for b in items:
            if b.kind == 'space': words.append([]); words.append([b]); words.append([])
            else: words.append([b]) if not words else words[-1].append(b)
        for q in words:
            if not q: continue
            qw = sum(b.w for b in q)
            if cur and q[0].kind != 'space' and w + qw > width:
                k = s.breakpoint(cur, width) if math_line else None
                if k: out.append(cur[:k]); cur = cur[k:]
                else:
                    z = max((i for i, b in enumerate(cur) if b.kind != 'space'), default=0); z = z if z and cur[z].txt in ('=', '≈', '⇒') else len(cur)
                    out.append(cur[:z]); cur = cur[z:]
                while cur and cur[0].kind == 'space': cur.pop(0)
                w = sum(b.w for b in cur)
            if cur or q[0].kind != 'space': cur = cur + q; w += qw
        if cur: out.append(cur)
        for l in out:
            while l and l[-1].kind == 'space': l.pop()
        return [l for l in out if l]

    def breakpoint(s, cur, width):
        best = None; x = 0; eqs = 0
        for i, b in enumerate(cur):
            if x > width * .35 and eqs and b.txt in ('=', '≈'): best = i
            if b.txt == '⇒' and x > width * .35: best = i
            if b.txt in ('=', '≈'): eqs += 1
            if b.txt == '@': eqs = 0
            if b.kind == 'space' and i and (cur[i - 1].txt[-1:] in (',', ';') or cur[i - 1].txt[-1:] == '.' and not cur[i - 1].txt[:-1].isdigit()): eqs = 0; best = i + 1 if x > width * .35 else best
            x += b.w
        return best if best and best < len(cur) else None

    def flowing(s, t, size, color): s.ts.flow = True; return s.ts.parse(t, size, color)
    def text(s, t, width, size, x=0, color='ink', hang=0, keep=False, prefix=None, gap=.5):
        rows = []
        for n, l in enumerate(s.wrap(s.flowing(t, size, color), width - x)):
            b = s.ts.hbox(l); X = x + (hang if n else 0); rise = max(-.02, min(.028, s.rng.gauss(.008, .006) * s.ts.hand.messy * 2)); rise = math.copysign(min(abs(rise), size * .4 / max(b.w, 1)), rise)
            def draw(ox, y, l=l, b=b, X=X, n=n, rise=rise):
                c = s.pen.c
                if prefix and not n: prefix(ox, y)
                c.saveState(); c.translate(ox + X, y); c.rotate(math.degrees(math.atan(rise))); s.mark(l, b, size); b.draw(0, 0); s.pen.hidden(b.txt, 0, 0, b.w, size * .7); c.restoreState()
            rows.append(Row(max(b.h, size * .5), max(b.d, size * .12) + (size * .2 if any(getattr(q, 'ul', False) for q in l) else 0), size * gap, draw, keep or n < 0, X + b.w))
        return rows

    def mark(s, l, b, size):
        """Green underline under written answers, line by line."""
        x = 0; a = None; y = -max(b.d, size * .12) - size * .1; v = lambda: y + s.rng.uniform(-.7, .4)
        for q in l + [None]:
            on = q is not None and getattr(q, 'ul', False)
            if on and a is None: a = x
            if not on and a is not None: s.pen.stroke([(a - 2, v()), (a + (x - a) * .4, v()), (x + 2, v())], 'green', size * .075); a = None
            if q is not None: x += q.w

    def table(s, q, width, size):
        n = max(map(len, q)); z = size * .92
        while True:
            cells = [[s.ts.group(c, z, 'ink') for c in r] + [None] * (n - len(r)) for r in q]; pad = z * (.5 if z > 10 else .36); cw = [max([r[i].w for r in cells if r[i]] or [0]) + 2 * pad for i in range(n)]
            if sum(cw) <= width or z < 7.4: break
            z *= .95
        if sum(cw) > width: s.wide = max(s.wide, sum(cw) / width)
        W = sum(cw); out = []; m = len(cells)
        for k, r in enumerate(cells):
            h = max([max(b.h, z * .5) for b in r if b]) + z * .3; d = max([max(b.d, z * .1) for b in r if b]) + z * .26
            def draw(X, y, r=r, h=h, d=d, k=k):
                x = X
                for i, b in enumerate(r):
                    if b: b.draw(x + (cw[i] - b.w) / 2 + s.rng.uniform(-1, 1), y + s.rng.uniform(-.5, .5))
                    x += cw[i]
                    if i < n - 1: s.pen.line(x, y + h + .3, x, y - d - .3, 'ink', 1, .5)
                if k == 0: s.pen.line(X, y - d, X + W, y - d, 'ink', 1, .8)
            out.append(Row(h, d, z * .5 if k == m - 1 else 0, draw, k < m - 1, W))
        return out

    def rows(s, blocks, width, size):
        out, ind, flt = [], 0, None
        def put(rs):
            nonlocal flt
            for r in rs:
                out.append(r)
                if flt:
                    flt[1] -= r.h + r.d + r.gap
                    if flt[1] <= 0: flt = None
        def clear():
            nonlocal flt
            if flt: out.append(Row(0, flt[1], size * .3, lambda x, y: None, False, 0)); flt = None
        eqx = None; blocks = list(blocks)
        while blocks and blocks[-1][0] == 'space': blocks.pop()
        while blocks and blocks[0][0] == 'space': blocks.pop(0)
        for b in blocks:
            k = b[0]; w = width - (flt[0] + size if flt else 0)
            if k == 'space': put([Row(0, size * .35, 0, lambda x, y: None, False, 0)]) if out else None
            elif k == 'rule':
                clear(); ind = 0; put([Row(size * .2, size * .5, size * .4, lambda x, y: s.pen.line(x - size, y, x + width * .96, y + s.rng.uniform(-1, 3), 'ink', 1, 1.6), False, width)])
            elif k == 'part':
                lab = s.ts.group(b[1], size * 1.08, 'ink'); ind = max(size * 1.75, lab.w + size * .55)
                pre = lambda x, y, lab=lab: lab.draw(x, y); put([Row(0, size * .25, 0, lambda x, y: None, True, 0)] if out else []); put(s.text(b[2], w, size, ind, hang=size, prefix=pre) if b[2] else [Row(lab.h, lab.d, size * .3, pre, True, lab.w)])
            elif k == 'label': ind = 0 if not s.board else ind; put(s.text(b[1], w, size * 1.05, ind, 'label', keep=True, gap=.35))
            elif k == 'bullet':
                x = ind + b[2] * size * .8 + size
                put(s.text(b[1], w, size, x, prefix=lambda X, y, x=x: s.pen.line(X + x - size * .75, y + size * .18, X + x - size * .45, y + size * .2, 'ink'), gap=.42))
            elif k == 'line':
                x = ind + (0 if s.board else size * .9) + b[2] * size * .8
                if b[1][0] in '=≈' and eqx is not None: x = eqx
                else:
                    it = s.ts.parse(b[1], size); st = s.rng.getstate(); e = x; eqx = None
                    for q in it:
                        if q.txt == '=': eqx = e; break
                        e += q.w
                    if eqx and eqx > width * .5: eqx = None
                put(s.text(b[1], w, size, x, hang=size * .9))
            elif k == 'table': clear(); rs = s.table(b[1], width, size); put([r._replace(draw=lambda x, y, r=r, i=max(0, min(ind, width - rs[0].w)): r.draw(x + i, y)) for r in rs])
            elif k in ('sketch', 'plot', 'note'):
                if k == 'note':
                    rs = s.text(b[1], width * .3, size * .88, size * .7, 'label', gap=.3); W = max(r.w for r in rs); H = sum(r.h + r.d + r.gap for r in rs); right = True
                    def dr(X, Y, rs=rs, H=H):
                        y = Y + H; s.pen.line(X, Y + H - 1, X, Y + size * .2, 'green', 1, .8)
                        for r in rs: y -= r.h; r.draw(X, y); y -= r.d + r.gap
                    bx = Box(W, H, 0, dr)
                else:
                    W, H = b[2], b[3]
                    if W > width: H *= width / W; W = width
                    bx = (sketch if k == 'sketch' else plot)(s.ts, b[1], W, H, size * .92); right = b[4]
                if right and W < width * .62:
                    clear(); flt = [W, H + size * .6]; out.append(Row(0, 0, 0, lambda x, y, bx=bx, W=W, H=H: bx.draw(x + width - W, y - H), H, W))
                else: clear(); put([Row(H + size * .3, 0, size * .5, lambda x, y, bx=bx, i=min(ind, width - W): bx.draw(x + i, y), False, W)])
        clear(); return out


def height(rs): return sum(r.h + r.d + r.gap for r in rs)
def split(rs, H):
    """Cut rows into page-high pieces, never right after a heading or through a figure."""
    out, cur, y = [], [], 0; i = 0
    while i < len(rs):
        j = i; need = 0
        while True:
            need += rs[j].h + rs[j].d; f = rs[j].keep
            if f is not True and f: need = max(need, f)
            if f is True and j + 1 < len(rs) and need < H * .6: need += rs[j].gap; j += 1
            else: break
        if cur and y + need > H: out.append(cur); cur, y = [], 0
        for r in rs[i:j + 1]: cur.append(r); y += r.h + r.d + r.gap
        i = j + 1
    return out + [cur] if cur else out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A = ap.add_argument
    A('src'); A('out'); A('--layout', default='board', choices=['board', 'page']); A('--hand'); A('--paper', default='black', choices=['black', 'white'])
    A('--lines', default='none', choices=['none', 'ruled', 'grid', 'dots']); A('--size', type=float); A('--messy', type=float); A('--seed', type=int, default=11)
    a = ap.parse_args(); rng = random.Random(a.seed); board = a.layout == 'board'
    own = os.path.join(ASSETS, 'my_hand.json'); learned = None if a.hand == 'builtin' else a.hand or (own if os.path.exists(own) else None)
    if learned and not os.path.exists(learned): raise SystemExit(f'No handwriting file at {learned}')
    for n, f in (('PPL', 'PlaypenLatin.ttf'), ('PPM', 'PlaypenMath.ttf')): pdfmetrics.registerFont(RLFont(n, os.path.join(ASSETS, 'fonts', f)))
    hand = Hand(rng, learned, a.messy if a.messy is not None else .55); col = WHITE if a.paper == 'white' else DARK
    S = 5 if board else 1; PW, PH = (1000, 1000) if board else (612, 792); c = canvas.Canvas(a.out, pagesize=(PW * S, PH * S)); probs, title, sub = read(a.src)
    c.setTitle(title or os.path.splitext(os.path.basename(a.out))[0]); pages = 0

    def start():
        nonlocal pages
        if pages: c.showPage()
        pages += 1; c.scale(S, S); c.setFillColor(col['bg']); c.rect(0, 0, PW, PH, stroke=0, fill=1); g = 22 if a.lines == 'ruled' else 15; c.setStrokeColor(col['rule']); c.setFillColor(col['rule']); c.setLineWidth(.5)
        if a.lines in ('ruled', 'grid'): [c.line(0, y, PW, y) for y in range(g, PH, g)]
        if a.lines == 'grid': [c.line(x, 0, x, PH) for x in range(g, PW, g)]
        if a.lines == 'dots': [c.circle(x, y, .7, stroke=0, fill=1) for x in range(g, PW, g) for y in range(g, PH, g)]

    pen = Pen(c, hand, col, None); ts = Typesetter(pen); lay = Layout(ts, board)
    def run(rs, x, y):
        for r in rs: y -= r.h; r.draw(x, y); y -= r.d + r.gap
        return y

    if board:
        CW, left, top, bot = 500, 62, 20, 24
        def plan(size):
            """Problems fill the two columns left to right; a row of the grid is as tall as its longest problem."""
            cells = []
            for n, head, bl in probs:
                if head: bl = [('label', head)] + bl
                for i, piece in enumerate(split(lay.rows(bl, CW - left - 18, size), PH - top - bot) or [[]]): cells.append((n if i == 0 else '', piece, max(height(piece) + top + bot, 95)))
            pgs, cur, y = [], [], 0
            for i in range(0, len(cells), 2):
                q = cells[i:i + 2]; h = max(v[2] for v in q)
                if cur and y + h > PH: pgs.append(cur); cur, y = [], 0
                cur.append((q, h)); y += h
            return pgs + [cur] if cur else pgs
        sizes = [a.size] if a.size else [17, 16, 15, 14, 13, 12.5]; st = rng.getstate(); best = None; pen.width = .78
        for z in sizes:
            rng.setstate(st); hand.last = {}; lay.wide = 0; p = plan(z); score = (len(p), lay.wide > 1)
            if best is None or score < best[0]: best = (score, z, p, lay.wide)
        _, size, pgs, lay.wide = best
        for pg in pgs:
            start(); y = PH; extra = (PH - sum(h for _, h in pg)) / len(pg)
            for k, (q, h) in enumerate(pg):
                h += extra
                for i, (n, rs, _) in enumerate(q):
                    x = i * CW; run(rs, x + left, y - top)
                    if n:
                        z = 40 if len(n) < 2 else 30; b = None; keepw, pen.width = pen.width, 1.7; b = ts.group(n, z, 'ink'); cx, cy, R = x + 30, y - 31, 21
                        b.draw(cx - b.w / 2, cy - z * .3); pen.oval(cx - R, cy - R, 2 * R, 2 * R, 'ink', 1.7, raw=True); pen.width = keepw
                y -= h
                if k < len(pg) - 1: pen.line(0, y, PW, y, 'ink', 1.3, 0, raw=True)
            pen.line(CW, 0, CW, PH, 'ink', 1.3, 0, raw=True)
        info = f'{pages} board page(s), text size {size:g}'
    else:
        size = a.size or 15.5; ML, MT, MB = 50, 44, 42; W = PW - 2 * ML; rs = []; pen.width = .95
        if title: rs += lay.text(title, W, size * 1.55, gap=.15, keep=True)
        if sub: rs += lay.text(sub, W, size * .95, color='dim', gap=.6)
        for n, head, bl in probs:
            if n or head:
                t = f'{n}. {head}'.strip() if n else head; h = lay.text(t, W, size * 1.28, keep=True, gap=.5)
                q = h[-1]; h[-1] = q._replace(draw=lambda x, y, q=q: (q.draw(x, y), pen.stroke([(x - 2, y - size * .36), (x + q.w * .5, y - size * .42), (x + q.w + 5, y - size * .3)], 'ink', 1.5))); rs += [Row(0, size * .7, 0, lambda x, y: None, True, 0)] + h
            rs += lay.rows(bl, W, size)
        if a.lines == 'ruled':  # sit every line of writing on a rule
            up = lambda v: math.ceil(round(v / 22, 3)) * 22
            rs = [r._replace(h=0, d=0, gap=0) if not r.h and not r.w else r if not r.h else r._replace(h=up(r.h), d=22 if r.d > 8 else 0, gap=0, draw=lambda x, y, r=r: r.draw(x, y + 2.5)) for r in rs]
        for i, piece in enumerate(split(rs, PH - MT - MB)):
            start(); run(piece, ML, PH - MT)
            if i: b = ts.group(str(i + 1), size * .85, 'dim'); b.draw(PW - ML - b.w, 22)
        info = f'{pages} page(s), text size {size:g}'
    c.save(); print(f'{a.out}: {info}')
    if lay.wide > 1: print(f'WARNING: a table is {lay.wide:.0%} of the width available; split it or shorten its cells', file=sys.stderr)
    if hand.missing: print('WARNING: no shape for these characters, drawn as empty boxes: ' + ' '.join(sorted(hand.missing)), file=sys.stderr)
    extra = sorted(hand.filled_in - set('"!?#$;')) if learned else []
    if extra: print('Not in this handwriting yet, so the built-in letter was used: ' + ' '.join(extra))

if __name__ == '__main__': main()
