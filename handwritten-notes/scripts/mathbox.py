"""Inline text and math -> boxes. A Box knows its size and draws itself on the pen."""
import math, re
from hand import ALIAS

SYM = dict(alpha='α', beta='β', gamma='γ', delta='δ', epsilon='ε', varepsilon='ε', zeta='ζ', eta='η', theta='θ', iota='ι', kappa='κ',
    mu='μ', nu='ν', xi='ξ', pi='π', rho='ρ', sigma='σ', tau='τ', phi='φ', varphi='φ', chi='χ', psi='ψ', omega='ω', Gamma='Γ',
    Delta='Δ', Theta='Θ', Lambda='Λ', Xi='Ξ', Pi='Π', Sigma='Σ', Phi='Φ', Psi='Ψ', Omega='Ω', partial='∂', nabla='∇', infty='∞',
    times='×', cdot='·', div='÷', pm='±', leq='≤', le='≤', geq='≥', ge='≥', neq='≠', ne='≠', approx='≈', propto='∝', to='→',
    rightarrow='→', leftarrow='←', leftrightarrow='↔', Rightarrow='⇒', implies='⇒', iff='↔', Leftrightarrow='↔', therefore='∴',
    angle='∠', perp='⊥', parallel='∥', circ='°', degree='°', prime="'", ldots='...', dots='...', cdots='...', checkmark='✓', ell='l', quad='  ', qquad='    ',
    lambda_='λ', **{'lambda': 'λ', 'in': '∈'})
WORDS = {'sin', 'cos', 'tan', 'ln', 'log', 'exp', 'max', 'min', 'sinh', 'cosh', 'tanh', 'arctan', 'det'}
SUPS = dict(zip('⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺', '0123456789-+')); SUBS = dict(zip('₀₁₂₃₄₅₆₇₈₉', '0123456789'))


class Box:
    def __init__(s, w, h, d, draw, txt='', kind='box'): s.w, s.h, s.d, s.draw, s.txt, s.kind = w, h, d, draw, txt, kind


def prep(t):
    t = re.sub(r'\\begin\{(cases|[bpv]?matrix)\}(.*?)\\end\{\1\}', lambda m: '\\' + m[1] + '{' + m[2] + '}', t)
    t = re.sub(r'\\(left|right|displaystyle|big|Big|bigg)(?![A-Za-z])', '', t).replace(r'\dfrac', r'\frac').replace(r'\tfrac', r'\frac')
    t = re.sub(r'(?<!\\)\\[,;:!>\s]', ' ', t)  # spacing commands; the lookbehind leaves the \\\\ between matrix rows alone
    t = re.sub(r'(?<!\\)\\(thinspace|medspace|thickspace|enspace|nobreakspace|space)(?![A-Za-z])', ' ', t)
    t = re.sub('[\u200b-\u200f\u2060\ufeff\u00ad]', '', t)
    t = re.sub('[' + ''.join(SUPS) + ']+', lambda m: '^{' + ''.join(SUPS[c] for c in m[0]) + '}', t)
    return re.sub('[' + ''.join(SUBS) + ']+', lambda m: '_{' + ''.join(SUBS[c] for c in m[0]) + '}', t)


def split_top(s, sep):
    out, depth, cur, i = [], 0, '', 0
    while i < len(s):
        if s[i] == '{': depth += 1
        elif s[i] == '}': depth -= 1
        if depth == 0 and s.startswith(sep, i): out.append(cur); cur = ''; i += len(sep); continue
        cur += s[i]; i += 1
    return out + [cur]


class Typesetter:
    flow = False
    def __init__(s, pen): s.pen, s.hand, s.rng = pen, pen.hand, pen.rng

    # ---- pieces
    def word(s, t, size, color):
        lean = s.rng.gauss(0, .8) * s.hand.messy; gl = []; x = 0; h = d = 0; inword = re.search(r'[^\W\d_]{3,}', t)
        for ch in t:
            g = s.hand.glyph(ch, lean, inword)
            c = {'✓': 'green', '✗': 'red'}.get(ch, color)
            dot = ALIAS.get(ch, ch) == '·'  # a times sign needs room, or 4·144 reads as 4.144
            if dot: x += size * .13; g['strokes'] = [[(a, b + .07) for a, b in st] for st in g.get('strokes', ())]
            gl.append((x, g, c)); x += (g['adv'] + .13 * dot) * size
            ys = [p[1] for o in g.get('ops', ()) for p in o[1:]] + [p[1] for st in g.get('strokes', ()) for p in st]
            if ys: h, d = max(h, max(ys)), max(d, -min(ys))
        def draw(X, Y):
            for gx, g, c in gl: s.pen.glyph(g, X + gx, Y, size, c)
        return Box(x, h * size, d * size, draw, t)

    def hbox(s, items):
        w = sum(i.w for i in items)
        def draw(X, Y):
            for i in items: i.draw(X, Y); X += i.w
        return Box(w, max([i.h for i in items] or [0]), max([i.d for i in items] or [0]), draw, ''.join(i.txt for i in items))

    def group(s, t, size, color): return s.hbox(s.parse(t, size, color))

    def script(s, base, sub, sup, size, color, limits=False):
        ss = max(size * .68, 7.5)
        a = s.group(sub, ss, color) if sub is not None else None
        b = s.group(sup, ss, color) if sup is not None else None
        w = max(a.w if a else 0, b.w if b else 0)
        txt = base.txt + ('_' + a.txt if a else '') + ('^' + b.txt if b else '')
        if limits:
            W = max(base.w, w)
            ay = -(base.d + (a.h if a else 0) + size * .14); by = base.h + (b.d if b else 0) + size * .12
            def draw(X, Y):
                base.draw(X + (W - base.w) / 2, Y)
                if a: a.draw(X + (W - a.w) / 2, Y + ay)
                if b: b.draw(X + (W - b.w) / 2, Y + by)
            return Box(W + size * .08, by + b.h if b else base.h, -ay + a.d if a else base.d, draw, txt)
        tall = base.h + base.d > size * 1.15
        ay = -base.d - ss * .02 if tall else -size * .17
        by = base.h - ss * .35 if tall else max(size * .50, base.h - ss * .16)  # clearly above the line, so e^{-jw} never reads as e - jw
        if a and b: by = max(by, ay + a.h + b.d + size * .06)
        def draw(X, Y):
            base.draw(X, Y); x = X + base.w + size * .015
            if a: a.draw(x - (size * .1 if base.kind == 'int' else 0), Y + ay)
            if b: b.draw(x + (size * .1 if base.kind == 'int' else 0), Y + by)
        return Box(base.w + w + size * (.14 if base.kind == 'int' else .05), max(base.h, by + b.h if b else 0), max(base.d, -ay + a.d if a else 0), draw, txt)

    def frac(s, n, m, size, color):
        fs = max(size * .86, 8.5); a, b = s.group(n, fs, color), s.group(m, fs, color)
        w = max(a.w, b.w) + size * .3; ax, g = size * .2, size * .17
        ay, by = ax + g + a.d, ax - g - b.h
        def draw(X, Y):
            X += size * .06
            a.draw(X + (w - a.w) / 2, Y + ay); b.draw(X + (w - b.w) / 2, Y + by)
            s.pen.line(X, Y + ax, X + w, Y + ax, color, size * .058)
        return Box(w + size * .12, ay + a.h, -by + b.d, draw, f'({a.txt})/({b.txt})')

    def sqrt(s, t, idx, size, color):
        a = s.group(t, size, color); top = max(a.h, size * .5) + size * .13; lead = size * .46; bot = -a.d * .9
        i = s.group(idx, size * .55, color) if idx else None
        def draw(X, Y):
            a.draw(X + lead, Y); k = size * .058
            s.pen.stroke([(X + size * .04, Y + size * .24), (X + size * .13, Y + size * .29)], color, k)
            s.pen.stroke([(X + size * .13, Y + size * .29), (X + size * .24, Y + bot)], color, k)
            s.pen.stroke([(X + size * .24, Y + bot), (X + lead * .88, Y + top)], color, k)
            s.pen.line(X + lead * .88, Y + top, X + lead + a.w + size * .05, Y + top, color, k)
            if i: i.draw(X, Y + size * .36)
        return Box(lead + a.w + size * .1, top + size * .05, max(a.d, 0), draw, f'sqrt({a.txt})')

    def fence(s, ch, h, d, size, color):
        """A bracket stretched to height h above and d below the baseline."""
        w = size * (.34 if ch in '{}' else .25); t, b, m = h + size * .04, -d - size * .04, (h - d) / 2
        L = {'(': [[(.8, t), (.3, t - (t - b) * .25), (.2, m), (.3, b + (t - b) * .25), (.8, b)]],
             '[': [[(.8, t), (.25, t)], [(.25, t), (.25, b)], [(.25, b), (.8, b)]],
             '{': [[(.9, t), (.55, t - size * .1), (.5, (t + m) / 2), (.45, m + size * .12), (.12, m)], [(.12, m), (.45, m - size * .12), (.5, (b + m) / 2), (.55, b + size * .1), (.9, b)]],
             '|': [[(.5, t), (.5, b)]]}
        src = {')': '(', ']': '[', '}': '{'}.get(ch, ch)
        st = [[((1 - x if src != ch else x) * w, y) for x, y in q] for q in L[src]]
        def draw(X, Y):
            for q in st: s.pen.stroke([(X + x, Y + y) for x, y in q], color, size * .06)
        return Box(w, t, -b, draw, ch, 'fence')

    def grid(s, t, size, color, l, r):
        rows = [[s.group(c.strip(), size * .95, color) for c in split_top(q, '&')] for q in split_top(t, '\\\\') if q.strip()]
        n = max(map(len, rows)); cw = [max([q[i].w for q in rows if i < len(q)]) for i in range(n)]; gap = size * .75
        hs = [(max(max(c.h for c in q), size * .55), max(max(c.d for c in q), size * .18)) for q in rows]
        lead = size * .22; H = sum(a + b for a, b in hs) + lead * (len(rows) - 1); top = H / 2 + size * .2
        W = sum(cw) + gap * (n - 1); fl = s.fence(l, top, H - top, size, color) if l else None; fr = s.fence(r, top, H - top, size, color) if r else None
        def draw(X, Y):
            if fl: fl.draw(X, Y); X += fl.w + size * .1
            y = Y + top
            for q, (a, b) in zip(rows, hs):
                y -= a; x = X
                for i, c in enumerate(q): c.draw(x + (0 if l == '{' or not l else (cw[i] - c.w) / 2), y); x += cw[i] + gap
                y -= b + lead
            if fr: fr.draw(X + W + size * .1, Y)
        ex = (fl.w + size * .1 if fl else 0) + (fr.w + size * .1 if fr else 0)
        return Box(W + ex, top + size * .05, H - top + size * .05, draw, (l or '') + '; '.join(' '.join(c.txt for c in q) for q in rows) + (r or ''))

    def accent(s, kind, t, size, color):
        a = s.group(t, size, color)
        def draw(X, Y):
            a.draw(X, Y); c, y, k = X + a.w * .52, Y + a.h + size * .09, size * .058
            if kind in ('dot', 'ddot'):
                for dx in ([0] if kind == 'dot' else [-.09, .09]): s.pen.stroke([(c + dx * size, y), (c + dx * size + .4, y + .3)], color, k * 1.5)
            elif kind in ('bar', 'overline'): s.pen.line(X + size * .02, y, X + a.w, y, color, k)
            elif kind == 'hat': s.pen.stroke([(c - size * .12, y - size * .03), (c, y + size * .08)], color, k); s.pen.stroke([(c, y + size * .08), (c + size * .12, y - size * .03)], color, k)
            elif kind == 'vec': s.pen.arrow(X, y + size * .04, X + max(a.w, size * .4), y + size * .04, color, k, size * .12)
            elif kind in ('u', 'underline'): s.pen.line(X, Y - size * .15, X + a.w, Y - size * .15, color, k)
        up = 0 if kind in ('u', 'underline') else size * .2
        return Box(a.w, a.h + up, max(a.d, size * .2 if not up else 0), draw, a.txt)

    def ring(s, t, size, color, shape):
        """Answers, marked in green: b box, o filled oval, u underline."""
        a = s.group(t, size, color); box = shape != 'u'; p = size * (.45 if box else .05); q = size * .22; h, d = max(a.h, size * .5) + q, max(a.d, size * .1) + q
        if not box:
            def draw(X, Y): y = Y - max(a.d, size * .06) - size * .16; a.draw(X, Y); r = s.rng; s.pen.stroke([(X - size * r.uniform(0, .3), y + r.uniform(-.8, .3)), (X + a.w * .4, y + r.uniform(-.2, .9)), (X + a.w + size * r.uniform(0, .5), y + r.uniform(.2, 1.3))], 'green', 1)
            return Box(a.w, a.h, max(a.d, size * .06) + size * .24, draw, a.txt)
        def draw(X, Y):
            X += size * .1
            if shape == 'b': s.pen.box(X, Y - d, a.w + 2 * p, h + d, 'green', 1)
            else: s.pen.oval(X - size * .3, Y - d - size * .15, a.w + 2 * p + size * .6, h + d + size * .3, 'green', 1, True)
            a.draw(X + p, Y)
        e = size * .3 if shape == 'o' else 0
        return Box(a.w + 2 * p + size * .2 + e, h + 1 + e / 2, d + 1 + e / 2, draw, a.txt)

    def under(s, t, lab, size, color):
        a, b = s.group(t, size, color), s.group(lab, size * .75, 'label'); W = max(a.w, b.w); y0 = -a.d - size * .08; y1 = y0 - size * .2
        def draw(X, Y):
            x = X + (W - a.w) / 2; a.draw(x, Y); b.draw(X + (W - b.w) / 2, Y + y1 - b.h - size * .1); m = x + a.w / 2
            s.pen.stroke([(x, Y + y0), (x + size * .1, Y + (y0 + y1) / 2), (m - size * .12, Y + (y0 + y1) / 2), (m, Y + y1)], color, size * .05)
            s.pen.stroke([(m, Y + y1), (m + size * .12, Y + (y0 + y1) / 2), (x + a.w - size * .1, Y + (y0 + y1) / 2), (x + a.w, Y + y0)], color, size * .05)
        return Box(W, a.h, -y1 + b.h + b.d + size * .1, draw, f'{a.txt} [{b.txt}]')

    # ---- parser: returns boxes; kind 'space' is where a line may break
    def parse(s, t, size, color='ink'):
        t = re.sub(r'==(?=\S)(.+?)==', lambda m: '**' + m[1].replace('**', '') + '**', t)
        t = prep(re.sub(r'\*\*(.+?)\*\*', lambda m: '\\under{' + m[1] + '}', t)); out = []; i = 0; run = ''
        flow, s.flow = s.flow, False  # flow: this is a running line, so long underlined words may wrap
        def flush():
            nonlocal run
            if run: out.append(s.word(run, size, color)); run = ''
        def arg(i):
            while i < len(t) and t[i] == ' ': i += 1
            if i < len(t) and t[i] == '{':
                d = 1; j = i + 1
                while j < len(t) and d: d += (t[j] == '{') - (t[j] == '}'); j += 1
                if d: raise SystemExit(f'Unbalanced {{ in: {t}')
                return t[i + 1:j - 1], j
            return t[i:i + 1], i + 1
        def bare(i):
            m = re.compile(r'\{').match(t, i)
            if m: return arg(i)
            m = re.compile(r'-?\\[A-Za-z]+|[^\W\d_]+|\d+' if t[i - 1] == '_' else r"-?\\[A-Za-z]+|-?\d+(?:\.\d+)?|-?[^\W\d_]|[+*'-]").match(t, i)
            return (m[0], m.end()) if m else (None, i)
        while i < len(t):
            c = t[i]
            if c == '\\' and i + 1 < len(t):
                m = re.compile(r'\\([A-Za-z]+)').match(t, i)
                if not m: run += t[i + 1]; i += 2; continue
                n = m[1]; j = m.end()
                if n == 'frac': flush(); a, j = arg(j); b, j = arg(j); out.append(s.frac(a, b, size, color))
                elif n == 'sqrt':
                    flush(); idx = None
                    if t[j:j + 1] == '[': k = t.index(']', j); idx, j = t[j + 1:k], k + 1
                    a, j = arg(j); out.append(s.sqrt(a, idx, size, color))
                elif n in ('cases', 'matrix', 'bmatrix', 'pmatrix', 'vmatrix'):
                    flush(); a, j = arg(j)
                    out.append(s.grid(a, size, color, *{'cases': ('{', ''), 'pmatrix': ('(', ')'), 'vmatrix': ('|', '|')}.get(n, ('[', ']'))))
                elif n in ('dot', 'ddot', 'bar', 'overline', 'hat', 'vec', 'u', 'underline'): flush(); a, j = arg(j); out.append(s.accent(n, a, size, color))
                elif n == 'under' and flow and re.search(r'[^\W\d_]{2,}\s+\S*[^\W\d_]{2,}', arg(j)[0]):
                    flush(); a, j = arg(j); q = s.parse(a, size, color)
                    for b in q: b.ul = True
                    out += q
                elif n in ('boxed', 'box', 'circled', 'under'): flush(); a, j = arg(j); out.append(s.ring(a, size, color, {'circled': 'o', 'under': 'u'}.get(n, 'b')))
                elif n == 'underbrace':
                    flush(); a, j = arg(j)
                    if t[j:j + 1] == '_': j += 1
                    b, j = arg(j); out.append(s.under(a, b, size, color))
                elif n in ('text', 'mathrm', 'mathbf', 'mathcal', 'operatorname'): flush(); a, j = arg(j); out += s.parse(a, size, color)
                elif n in ('label', 'blue', 'red', 'green', 'orange', 'dim'): flush(); a, j = arg(j); out += s.parse(a, size, n)
                elif n in ('int', 'oint', 'sum', 'prod'):
                    flush(); ch = {'int': '∫', 'oint': '∫', 'sum': 'Σ', 'prod': 'Π'}[n]; b = s.word(ch, size * (1.55 if ch == '∫' else 1.35), color); off = -size * (.22 if ch == '∫' else .12)
                    def mk(b=b, off=off): return Box(b.w, b.h + off, b.d - off, lambda X, Y: b.draw(X, Y + off), ch, 'int' if ch == '∫' else 'op')
                    q = mk()
                    if n == 'oint':
                        g = q; q = Box(g.w, g.h, g.d, lambda X, Y: (g.draw(X, Y), s.pen.oval(X + g.w * .2, Y + size * .08, g.w * .6, size * .3, color, size * .05)), '∮', 'int')
                    out.append(q)
                elif n == 'lim': flush(); b = s.word('lim', size, color); b.kind = 'op'; out.append(b)
                elif n in SYM:
                    if SYM[n].isspace(): flush(); out.append(Box(size * .32 * len(SYM[n]), 0, 0, lambda X, Y: None, ' ', 'space'))
                    else: run += SYM[n]
                elif n in WORDS: run += n
                else: raise SystemExit(f'Unknown command \\{n} in: {t}')
                i = j
            elif c in '_^' and (run or out) and not (run == '' and out[-1].kind == 'space'):
                base = re.search(r'[A-Za-z]*$', run)[0]
                if c == '_' and t[i + 1:i + 2] != '{' and len(base) > 3 and base not in WORDS: run += c; i += 1; continue
                a, j = bare(i + 1)
                if a is None: run += c; i += 1; continue
                bar = run.endswith('|') and run.count('|') % 2 and (len(run) > 1 or out and out[-1].kind != 'space')
                if bar: run = run[:-1]
                flush(); sub, sup = (a, None) if c == '_' else (None, a)
                if bar: l = out[-1]; out.append(s.fence('|', max(l.h, size * .68) + size * .08, max(l.d, 0) + size * .16, size, color))  # evaluated from a to b
                if j < len(t) and t[j] in "_^'" and t[j] != c:
                    if t[j] == "'" and c == '_' : sup = "'"; j += 1
                    elif t[j] != "'":
                        b, j2 = bare(j + 1)
                        if b is not None: j = j2; sub, sup = (sub, b) if c == '_' else (b, sup)
                b = out.pop()
                if b.kind == 'fence' and b.txt != '|': b = s._join(out, b, size, color)
                q = s.script(b, sub, sup, size, color, b.kind == 'op'); out.append(q); i = j
            elif c.isspace():
                flush(); n = len(t[i:]) - len(t[i:].lstrip()); i += n
                out.append(Box(size * .31 * min(n, 4), 0, 0, lambda X, Y: None, ' ', 'space'))
            elif c in '()[]': flush(); b = s.word(c, size, color); b.kind = 'fence'; out.append(b); i += 1
            elif c in '{}': i += 1
            else: run += c; i += 1
        flush(); s._stretch(out, size, color); return out

    def _join(s, out, close, size, color):
        """A script on a closing bracket belongs to the (possibly tall) whole; stretch that pair first."""
        want = {')': '(', ']': '['}.get(close.txt)
        if want is None: return close
        depth = 1
        for k in range(len(out) - 1, -1, -1):
            if out[k].kind == 'fence': depth += (out[k].txt == close.txt) - (out[k].txt == want)
            if depth == 0:
                inner = out[k + 1:]; h, d = max([b.h for b in inner] or [0]), max([b.d for b in inner] or [0])
                if h + d > size * 1.25: out[k] = s.fence(want, h, d, size, color); out[k].kind = 'done'; return s.fence(close.txt, h, d, size, color)
                break
        return close

    def _stretch(s, out, size, color):
        st = []
        for k, b in enumerate(out):
            if b.kind != 'fence': continue
            if b.txt in '([': st.append(k)
            elif st and b.txt in ')]':
                o = st.pop(); inner = out[o + 1:k]; h, d = max([q.h for q in inner] or [0]), max([q.d for q in inner] or [0])
                if h + d > size * 1.25:
                    for z in (o, k): out[z] = s.fence(out[z].txt, h, d, size, color)
