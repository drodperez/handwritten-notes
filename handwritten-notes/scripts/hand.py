"""Letter shapes. Every call to Hand.glyph() returns a slightly different drawing of the character.

Sources, first match wins: the person's own letters (assets/my_hand.json, made by my_hand.py), the built-in
handwriting (assets/hand.json), the pen-stroke symbols below, then plain shapes in assets/print.json.
Units are ems: baseline at y=0, y up.
"""
import json, math, os

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets')

# Symbols written as pen strokes: (advance, [stroke, ...])
STROKES = {
    '/': (.40, [[(.05, -.09), (.2, .28), (.35, .68)]]),
    '=': (.5, [[(.08, .27), (.42, .285)], [(.07, .13), (.43, .14)]]), '-': (.38, [[(.07, .20), (.31, .215)]]),
    '<': (.46, [[(.38, .42), (.08, .22)], [(.08, .22), (.4, .03)]]), '>': (.46, [[(.08, .42), (.38, .22)], [(.38, .22), (.07, .03)]]),
    ':': (.24, [[(.11, .33), (.125, .315)], [(.11, .02), (.125, .01)]]), '.': (.2, [[(.09, .02), (.105, .01)]]),
    "'": (.16, [[(.09, .64), (.07, .5)]]), '"': (.26, [[(.09, .64), (.07, .5)], [(.19, .64), (.17, .5)]]), '•': (.3, [[(.1, .2), (.12, .2)]]),
    '[': (.32, [[(.27, .62), (.1, .61)], [(.1, .61), (.09, -.12)], [(.09, -.12), (.27, -.12)]]), ']': (.32, [[(.05, .62), (.22, .61)], [(.22, .61), (.23, -.12)], [(.23, -.12), (.05, -.12)]]),
    '|': (.26, [[(.13, .64), (.125, -.12)]]), '*': (.34, [[(.17, .42), (.17, .14)], [(.06, .36), (.28, .2)], [(.28, .36), (.06, .2)]]),
    'W': (.72, [[(.07, .58), (.17, .05), (.22, .02)], [(.22, .02), (.36, .42)], [(.36, .42), (.46, .04), (.52, .02)], [(.52, .02), (.66, .6)]]),
    'J': (.46, [[(.12, .59), (.42, .6)], [(.29, .6), (.3, .16), (.2, .01), (.06, .1)]]),
    '→': (.72, [[(.06, .22), (.35, .23), (.64, .22)], [(.48, .35), (.65, .22), (.49, .09)]]),
    '←': (.72, [[(.66, .22), (.35, .23), (.08, .22)], [(.24, .35), (.07, .22), (.23, .09)]]),
    '↔': (.8, [[(.08, .22), (.4, .23), (.72, .22)], [(.58, .35), (.73, .22), (.59, .09)], [(.22, .35), (.07, .22), (.21, .09)]]),
    '↑': (.4, [[(.2, -.08), (.2, .6)], [(.07, .43), (.2, .61), (.33, .44)]]),
    '↓': (.4, [[(.2, .6), (.2, -.08)], [(.07, .09), (.2, -.09), (.33, .08)]]),
    '⇒': (.76, [[(.06, .29), (.56, .29)], [(.06, .15), (.56, .15)], [(.46, .42), (.68, .22), (.47, .02)]]),
    '∈': (.5, [[(.44, .44), (.22, .42), (.08, .22), (.22, .02), (.44, 0)], [(.1, .22), (.4, .22)]]),
    '∇': (.6, [[(.04, .56), (.3, .0)], [(.3, .0), (.56, .56)], [(.56, .56), (.04, .56)]]),
    '∝': (.6, [[(.54, .36), (.4, .3), (.26, .12), (.12, .12), (.07, .22), (.14, .34), (.27, .32), (.4, .13), (.54, .08)]]),
    '✓': (.6, [[(.05, .24), (.2, .03)], [(.2, .03), (.33, .3), (.56, .58)]]),
    '✗': (.5, [[(.07, .46), (.41, .02)], [(.41, .47), (.06, .03)]]),
    '∴': (.5, [[(.24, .38), (.26, .38)], [(.09, .06), (.11, .06)], [(.39, .06), (.41, .06)]]),
    '∠': (.56, [[(.46, .46), (.06, .01)], [(.06, .01), (.52, .01)]]),
    '⊥': (.54, [[(.27, .5), (.27, .0)], [(.05, .0), (.5, .0)]]),
    '∥': (.34, [[(.1, .56), (.1, -.04)], [(.23, .56), (.23, -.04)]]),
}
ALIAS = {'µ': 'μ', '∆': 'Δ', 'Ω': 'Ω', '‐': '-', '‑': '-', '–': '-', '—': '-', '’': "'", '‘': "'", '“': '"', '”': '"',
         '✔': '✓', '✘': '✗', '✕': '✗', '⟂': '⊥', '‖': '∥', '⋅': '·', '∗': '*', '′': "'", '″': '"', 'ϕ': 'φ', 'ϵ': 'ε',
         '⟶': '→', '➜': '→', '➔': '→', '−': '-', ' ': ' ', '●': '•'}


class Hand:
    def __init__(self, rng, learned=None, messy=1.0):
        self.rng, self.messy, self.last, self.missing = rng, messy, {}, set()
        read = lambda p: json.load(open(p, encoding='utf8'))['glyphs']
        self.own = read(learned) if learned else {}; self.built = read(os.path.join(ASSETS, 'hand.json'))
        self.print = read(os.path.join(ASSETS, 'print.json')); self.filled_in = set()

    def variants(self, ch, word=False):
        for hand in (self.own, self.built):
            if word and ch + '.word' in hand: return hand[ch + '.word']  # some letters are written differently in words and in math
            if ch in hand: return hand[ch]
            if hand is self.own and hand and ch.strip(): self.filled_in.add(ch)
            if hand is self.built and ch == 'K': return hand['k']
        if ch in STROKES: return [{'adv': STROKES[ch][0], 'strokes': STROKES[ch][1]}]
        if ch in self.print: return self.print[ch]
        if not ch.strip(): return [{'adv': .31, 'strokes': []}]
        self.missing.add(ch)
        return [{'adv': .5, 'strokes': [[(.06, 0), (.44, 0)], [(.44, 0), (.44, .55)], [(.44, .55), (.06, .55)], [(.06, .55), (.06, 0)]]}]

    def glyph(self, ch, lean=0.0, word=False):
        """One drawing: {'adv', 'ops' (filled outline) and/or 'strokes' (pen lines), 'bold'}"""
        r, m = self.rng, self.messy
        ch = ALIAS.get(ch, ch)
        vs = self.variants(ch, word)
        picks = [i for i in range(len(vs)) if i != self.last.get(ch)] or [0]
        i = r.choice(picks); self.last[ch] = i; g = vs[i]
        # bend the whole shape with slow waves, so the outline itself changes instead of only its angle
        amp = .013 * m; w = [(r.uniform(-amp, amp), r.uniform(3, 7.5), r.uniform(3, 7.5), r.uniform(0, 6.28)) for _ in range(4)]
        rot = math.radians(r.gauss(lean, 1.5 * m)); cs, sn = math.cos(rot), math.sin(rot)
        sx, sy, sk = 1 + r.gauss(0, .035 * m), 1 + r.gauss(0, .035 * m), r.gauss(0, .035 * m); dy = r.gauss(0, .014 * m)
        cx = g['adv'] / 2
        def f(p):
            x, y = p
            x2 = x + sum(a * math.sin(kx * x + ky * y + ph) for a, kx, ky, ph in w[:2])
            y2 = y + sum(a * math.sin(kx * x + ky * y + ph) for a, kx, ky, ph in w[2:])
            x2 = (x2 - cx) * sx + y2 * sk; y2 *= sy
            return (cx + x2 * cs - y2 * sn, x2 * sn + y2 * cs + dy)
        out = {'adv': g['adv'] * sx + r.gauss(0, .009 * m), 'bold': max(0, g.get('bold', 0) + r.uniform(0, .010) * m)}
        if 'ops' in g: out['ops'] = [[o[0]] + [f(p) for p in o[1:]] for o in g['ops']]
        if 'strokes' in g: out['strokes'] = [[f(p) for p in s] for s in g['strokes']]
        return out
