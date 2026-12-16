#!/usr/bin/env python3
"""Learn someone's own handwriting from notes they already wrote (PDF, photo or scan; dark or light paper).

my_hand.py look NOTES [PAGE] OUT      numbers every pen mark and saves pictures OUT-1.png, OUT-2.png, ...
my_hand.py add  NOTES [PAGE] HAND.json "L3 1:s 2:e 5+6:i" "L4 ..."
                                      L3 is the green label in the picture; 5+6:i joins marks 5 and 6 into an i
my_hand.py show HAND.json OUT.png     draws every saved letter, with its drawing numbers
my_hand.py drop HAND.json J 2         removes drawing 2 of J
my_hand.py pack HAND.json OUT.zip     a copy of this skill with that handwriting set as the default

Letters are stored as pen-stroke centrelines in ems, so they can be redrawn at any size. Needs numpy and opencv.
"""
import json, math, os, shutil, subprocess, sys, tempfile, zipfile
import cv2, numpy as np

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
# character: (height, where it is anchored, anchor value) in ems
RULES = {}
for c in 'acemnorsuvwxzωαπεκν': RULES[c] = (.36, 'bottom', 0)
for c in 'ABCDEFGHIKLMNOPQRSTUVWXYZJ0123456789bdhkl/ΔΩδλθ&%∇∂ΣΦΓ!?': RULES[c] = (.60, 'bottom', 0)
RULES.update({'t': (.50, 'bottom', 0), 'i': (.50, 'bottom', 0), 'σ': (.42, 'bottom', 0), 'τ': (.42, 'bottom', 0), 'θ': (.56, 'bottom', 0), '@': (.50, 'bottom', -.06), '∂': (.56, 'bottom', 0),
    'f': (.72, 'top', .62), 'g': (.62, 'top', .36), 'y': (.66, 'top', .36), 'p': (.60, 'top', .36), 'ρ': (.60, 'top', .36), 'q': (.60, 'top', .36), 'γ': (.60, 'top', .36), 'η': (.56, 'top', .36), 'μ': (.52, 'top', .36), 'φ': (.70, 'mid', .16), 'β': (.78, 'top', .60),
    'j': (.72, 'top', .50), '(': (.85, 'mid', .2), ')': (.85, 'mid', .2), '[': (.80, 'mid', .22), ']': (.80, 'mid', .22), '∫': (.95, 'mid', .27), '+': (.28, 'mid', .2), '×': (.24, 'mid', .18), '≈': (.22, 'mid', .2), '∞': (.26, 'mid', .17), '⇒': (.30, 'mid', .2), '→': (.28, 'mid', .2),
    '≤': (.42, 'bottom', 0), '≥': (.42, 'bottom', 0), '±': (.42, 'bottom', 0), '<': (.36, 'mid', .22), '>': (.36, 'mid', .22), '=': (.14, 'mid', .2), '-': (.03, 'mid', .2), ':': (.32, 'bottom', 0), '°': (.16, 'top', .62), '✓': (.60, 'bottom', 0), ',': (.18, 'top', .06), '·': (.06, 'mid', .2), '.': (.05, 'bottom', 0)})


def page_image(path, page, width=2600):
    if not path.lower().endswith('.pdf'):
        im = cv2.imread(path)
        if im is None: sys.exit(f'Could not open {path}. Use a PDF, JPEG or PNG.')
        k = width / max(im.shape[:2]); return cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else im
    with tempfile.TemporaryDirectory() as d:
        if shutil.which('pdftoppm'):
            subprocess.run(['pdftoppm', '-f', str(page), '-l', str(page), '-scale-to', str(width), '-png', '-singlefile', path, d + '/a'], stderr=subprocess.DEVNULL); im = cv2.imread(d + '/a.png')
        else:
            try:
                import fitz; p = fitz.open(path)[page - 1]; k = width / max(p.rect.width, p.rect.height); p.get_pixmap(matrix=fitz.Matrix(k, k)).save(d + '/a.png'); im = cv2.imread(d + '/a.png')
            except ImportError:
                import pypdfium2; p = pypdfium2.PdfDocument(path)[page - 1]; p.render(scale=width / max(p.get_size())).to_pil().convert('RGB').save(d + '/a.png'); im = cv2.imread(d + '/a.png')
    if im is None: sys.exit(f'Could not draw page {page} of {path}.')
    return im


def marks(path, page, width=2600):
    """Find the pen marks on a page and group them into words and lines."""
    im = page_image(path, page, width); dark = np.median(im) < 110
    g = im.min(2) if dark else cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)  # on dark pages coloured marks drop out
    small = cv2.resize(g, None, fx=.125, fy=.125, interpolation=cv2.INTER_AREA); bg = cv2.resize(cv2.GaussianBlur(cv2.medianBlur(small, 31), (0, 0), 6), g.shape[::-1]).astype('float32')
    f = (g - bg) / np.maximum(255 - bg, 1) if dark else (bg - g) / np.maximum(bg, 1)
    f = np.clip(f, 0, 1); strong = np.percentile(f[f > .25], 80) if (f > .25).any() else 1; ink = (f > max(.22, strong * .5)).astype('uint8')
    n, lab, st, mid = cv2.connectedComponentsWithStats(ink, connectivity=8); hs = [s[3] for s in st[1:] if s[4] >= 14 and 7 < s[3] < g.shape[0] * .1]
    med = float(np.median(hs)) if hs else 0
    if med < 34 and width < 3000 and path.lower().endswith('.pdf'): return marks(path, page, int(width * min(3, max(1.3, 44 / max(med, 12)))))  # small writing: look closer
    if not hs: return g, lab, st, [], 20, f
    keep = [i for i in range(1, n) if st[i, 4] >= max(8, med * med * .008) and st[i, 3] < med * 9 and not (st[i, 2] > med * 14 and st[i, 3] < med) and st[i, 2] < g.shape[1] * .6]
    smear = np.zeros_like(ink)
    for i in keep:
        x, y, w, h = st[i, :4]
        if h > med * .45: p = int(med * .9); m = int(h * .22); smear[y + m:y + h - m + 1, max(0, x - p):x + w + p] = 1
    k, blobs, bst, _ = cv2.connectedComponentsWithStats(smear, connectivity=4); lines = {}
    for i in keep:
        x, y, w, h = st[i, :4]; c = blobs[int(mid[i][1]), int(mid[i][0])]
        if not c:  # dots, bars and commas join the closest line
            best = min(range(1, k), key=lambda b: max(0, bst[b, 0] - x - w, x - bst[b, 0] - bst[b, 2]) + 1.5 * max(0, bst[b, 1] - y - h, y - bst[b, 1] - bst[b, 3]), default=0)
            if best and max(0, bst[best, 1] - y - h, y - bst[best, 1] - bst[best, 3]) < med: c = best
        if c: lines.setdefault(c, []).append(i)
    order = sorted((c for c in lines if len(lines[c]) >= 2), key=lambda c: (round(bst[c, 1] / (med * 1.5)), bst[c, 0]))
    return g, lab, st, [sorted(lines[c], key=lambda i: st[i, 0]) for c in order], med, f


def look(path, page, out):
    g, lab, st, lines, med, f = marks(path, page); z = max(1.0, min(3.0, 46 / med)); strips = []
    for n, ids in enumerate(lines):
        for a in range(0, len(ids), 40):  # long lines are cut so the numbers stay readable
            part = ids[a:a + 40]; x0 = min(st[i, 0] for i in part) - 12; x1 = max(st[i, 0] + st[i, 2] for i in part) + 12; y0 = min(st[i, 1] for i in part) - 8; y1 = max(st[i, 1] + st[i, 3] for i in part) + 8
            x0, y0 = max(0, x0), max(0, y0); m = np.isin(lab[y0:y1, x0:x1], part); s = min(z, 1560 / (x1 - x0)); pic = 255 - cv2.resize((m * 255).astype('uint8'), None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
            o = np.full((pic.shape[0] + 46, pic.shape[1] + 92, 3), 255, 'uint8'); o[40:40 + pic.shape[0], 66:66 + pic.shape[1]] = pic[..., None]; cv2.putText(o, f'L{n + 1}', (4, 62), 0, .7, (0, 120, 0), 2, cv2.LINE_AA); ends = [-99, -99]
            for q, i in enumerate(part, a + 1):
                x = int((st[i, 0] + st[i, 2] / 2 - x0) * s) + 66 - 7; row = 0 if x > ends[0] else 1; ends[row] = x + 11 * len(str(q)) + 5; yy = 14 + 17 * row; col = (0, 0, 220) if row == 0 else (210, 80, 0)
                cv2.putText(o, str(q), (x, yy), 0, .5, col, 1, cv2.LINE_AA); cv2.line(o, (x + 7, yy + 3), (x + 7, max(yy + 3, int((st[i, 1] - y0) * s) + 38)), tuple(int(c * .35 + 165) for c in col), 1)
            strips.append(o)
    rows, cur = [], []  # words side by side, then rows stacked into pictures
    for o in strips + [None]:
        if cur and (o is None or sum(c.shape[1] for c in cur) + o.shape[1] > 1660):
            R = np.full((max(c.shape[0] for c in cur) + 4, 1660, 3), 255, 'uint8'); x = 0
            for c in cur: R[:c.shape[0], x:x + c.shape[1]] = c[:, :1660 - x]; x += c.shape[1]
            R[-1] = 215; rows.append(R); cur = []
        if o is not None: cur.append(o)
    pages, cur = [], []
    for o in rows:
        if cur and sum(c.shape[0] for c in cur) + o.shape[0] > 1500: pages.append(cur); cur = []
        cur.append(o)
    if cur: pages.append(cur)
    for k, p in enumerate(pages, 1): cv2.imwrite(f'{out}-{k}.png', np.vstack(p))
    print(f'{len(lines)} groups of writing in {len(pages)} picture(s): ' + ' '.join(f'{out}-{k}.png' for k in range(1, len(pages) + 1)) if pages else 'No handwriting found on this page.')


def thin(m):
    """Zhang-Suen thinning."""
    p = np.pad(m.astype('uint8'), 1)
    while True:
        gone = 0
        for step in (0, 1):
            n = [p[:-2, 1:-1], p[:-2, 2:], p[1:-1, 2:], p[2:, 2:], p[2:, 1:-1], p[2:, :-2], p[1:-1, :-2], p[:-2, :-2]]; B = sum(a.astype('int8') for a in n); A = sum(((n[i] == 0) & (n[(i + 1) % 8] == 1)).astype('int8') for i in range(8))
            c = (n[0] & n[2] & n[4], n[2] & n[4] & n[6]) if not step else (n[0] & n[2] & n[6], n[0] & n[4] & n[6]); kill = (p[1:-1, 1:-1] == 1) & (B >= 2) & (B <= 6) & (A == 1) & (c[0] == 0) & (c[1] == 0)
            p[1:-1, 1:-1][kill] = 0; gone += int(kill.sum())
        if not gone: return p[1:-1, 1:-1] > 0


def centrelines(mask):
    """Trace a pen mark to smooth centrelines, following the pen straight through crossings."""
    m = np.pad(mask.astype('uint8'), 4); k = max(1, int(round(90 / max(m.shape)))); m = cv2.resize(m * 255, None, fx=k * 2, fy=k * 2, interpolation=cv2.INTER_CUBIC)
    m = cv2.GaussianBlur(m, (0, 0), k * .8) > 127; thick = cv2.distanceTransform(m.astype('uint8'), cv2.DIST_L2, 5).max() * 2
    sk = thin(m); P = {(y, x) for y, x in zip(*np.where(sk))}
    nb = lambda p: [(p[0] + a, p[1] + b) for a in (-1, 0, 1) for b in (-1, 0, 1) if (a or b) and (p[0] + a, p[1] + b) in P]
    def links(p):  # neighbours, ignoring diagonals already reached through a side step
        n = nb(p); side = [q for q in n if q[0] == p[0] or q[1] == p[1]]
        return side + [q for q in n if q not in side and not any(abs(q[0] - s[0]) + abs(q[1] - s[1]) == 1 for s in side)]
    L = {p: links(p) for p in P}; nodes = {p for p in P if len(L[p]) != 2}; seen = set(); E = []
    def walk(a, b):
        path = [a, b]; seen.add((a, b))
        while path[-1] not in nodes:
            n = [q for q in L[path[-1]] if q != path[-2]]
            if not n or n[0] == path[0]: path += n[:1]; break
            path.append(n[0])
            if len(path) > 20000: break
        seen.add((path[-1], path[-2])); return path
    for p in nodes:
        for q in L[p]:
            if (p, q) not in seen: E.append(walk(p, q))
    left = P - {q for e in E for q in e} - nodes
    while left: p = min(left); e = walk(p, L[p][0]) if L[p] else [p]; E.append(e); left -= set(e) | {p}
    deg = lambda p: sum((e[0] == p) + (e[-1] == p) for e in E)
    E = [e for e in E if not (len(e) < thick * .75 and (deg(e[0]) == 1) != (deg(e[-1]) == 1))] or E  # skeleton whiskers
    E = [[np.array(p, float) for p in e] for e in E]
    def tang(e, end): q = e[::-1] if end else e; j = min(len(q) - 1, int(thick * 1.2) + 2); v = q[0] - q[j]; return v / (np.linalg.norm(v) + 1e-9)
    while True:  # join the straightest pair of ends that meet
        best = None
        for i in range(len(E)):
            for j in range(i + 1, len(E)):
                for a in (0, 1):
                    for b in (0, 1):
                        if np.linalg.norm(E[i][-a] - E[j][-b]) <= thick * .6:
                            s = float(tang(E[i], a) @ tang(E[j], b))
                            if s < -.45 and (best is None or s < best[0]): best = (s, i, j, a, b)
        if not best: break
        _, i, j, a, b = best; A = E[i] if a else E[i][::-1]; B = E[j][::-1] if b else E[j]; E = [e for k2, e in enumerate(E) if k2 not in (i, j)] + [A + B]
    out = []
    for e in E:
        q = np.array(e)[:, ::-1]
        if len(q) > 4:
            closed = np.linalg.norm(q[0] - q[-1]) < 3; r = int(thick * .9) + 3; x = np.linspace(-2, 2, 2 * r + 1); w = np.exp(-x * x / 2); w /= w.sum()
            pad = np.concatenate([q[-r - 1:-1], q, q[1:r + 1]]) if closed and len(q) > 2 * r else np.concatenate([2 * q[0] - q[1:r + 1][::-1], q, 2 * q[-1] - q[-r - 1:-1][::-1]]) if len(q) > r + 1 else None
            if pad is not None: q = np.stack([np.convolve(pad[:, i], w, 'valid') for i in (0, 1)], 1)
            q = cv2.approxPolyDP(q.astype('float32').reshape(-1, 1, 2), max(.5, thick * .06), False).reshape(-1, 2)
        out.append(q / (2 * k) - 4)
    return out


def add(path, page, hand, specs):
    g, lab, st, lines, med, f = marks(path, page); d = load(hand); took = {}
    for spec in specs:
        head, *parts = spec.split(); n = int(head.lstrip('Ll').rstrip(':'))
        if not 1 <= n <= len(lines): sys.exit(f'There is no {head}; this page has {len(lines)} groups.')
        ids = lines[n - 1]; got = []
        for part in parts:
            nums, ch = part.split(':', 1); ch = ch or ':'; sel = [ids[int(v) - 1] for v in nums.split('+')]
            x0, y0 = min(st[i, 0] for i in sel), min(st[i, 1] for i in sel); trace = []
            for i in sel: x, y, w, h = st[i, :4]; trace += [l + (x - x0, y - y0) for l in centrelines(lab[y:y + h, x:x + w] == i)]
            got.append((ch, trace))
        known = [RULES[c][0] / max(1, np.ptp(np.concatenate(l)[:, 1])) for c, l in got if c in RULES and RULES[c][0] >= .3]
        if not known: print(f'{head}: skipped, it needs at least one letter or digit to judge the size'); continue
        scale = float(np.median(known))
        for ch, l in got:
            p = np.concatenate(l); h = max(1e-6, np.ptp(p[:, 1])); H, how, at = RULES.get(ch, (h * scale, 'bottom', 0))
            s = min(max(scale, H / h * .9), H / h * 1.1) if H >= .1 else scale
            top, bot, left = p[:, 1].min(), p[:, 1].max(), p[:, 0].min(); base = {'bottom': bot * s + at, 'top': top * s + at, 'mid': (top + bot) / 2 * s + at}[how]; bear = .07 if ch in '.,·1l' else .055
            d['glyphs'].setdefault(ch, []).append({'adv': round(float(np.ptp(p[:, 0]) * s + 2 * bear), 4), 'strokes': [[[round(float((x - left) * s + bear), 4), round(float(base - y * s), 4)] for x, y in q] for q in l]}); took[ch] = took.get(ch, 0) + 1
    json.dump(d, open(hand, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':')); print('added:', ' '.join(f'{c}x{n}' for c, n in sorted(took.items()))); missing(d)


def missing(d):
    for name, s in (('lowercase', 'abcdefghijklmnopqrstuvwxyz'), ('capitals', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'), ('digits', '0123456789'), ('symbols', '+-=()/,.%')):
        m = [c for c in s if c not in d['glyphs']]
        if m: print(f'still missing {name}:', ' '.join(m))


def load(p): return json.load(open(p, encoding='utf8')) if os.path.exists(p) else {'about': 'Own handwriting', 'glyphs': {}}


def show(hand, out):
    from PIL import Image, ImageDraw, ImageFont
    G = load(hand)['glyphs']; rows = sorted(G.items()); n = min(8, max(len(v) for v in G.values())); cols = 3; R = math.ceil(len(rows) / cols); W, H = 52 + n * 62, 84; im = Image.new('RGB', (cols * W, R * H), (48, 47, 48)); D = ImageDraw.Draw(im)
    F = [ImageFont.truetype(os.path.join(ROOT, 'assets', 'fonts', f), 22) for f in ('PlaypenLatin.ttf', 'PlaypenMath.ttf')]; tiny = ImageFont.truetype(os.path.join(ROOT, 'assets', 'fonts', 'PlaypenLatin.ttf'), 11)
    for q, (ch, vs) in enumerate(rows):
        X, Y = (q // R) * W, (q % R) * H; D.text((X + 8, Y + 28), ch[0], (124, 194, 52), F[ord(ch[0]) > 0x24f]); D.line((X + 40, Y + 60, X + W - 8, Y + 60), (90, 90, 90))
        for i, g in enumerate(vs[:n]):
            D.text((X + 44 + i * 62, Y + 2), str(i), (150, 150, 150), tiny)
            for s in g['strokes']: D.line([(X + 46 + i * 62 + x * 72, Y + 60 - y * 72) for x, y in s], (255, 255, 255), 3, 'curve')
    im.save(out); print(out)


def pack(hand, out):
    name = os.path.basename(ROOT)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for base, dirs, files in os.walk(ROOT):
            dirs[:] = [x for x in dirs if x != '__pycache__' and not x.startswith('.')]
            for f in files:
                p = os.path.join(base, f); r = os.path.relpath(p, ROOT)
                if r != os.path.join('assets', 'my_hand.json'): z.write(p, os.path.join(name, r))
        z.write(hand, f'{name}/assets/my_hand.json')
    print(out)


if __name__ == '__main__':
    a = sys.argv[1:]; k = a.pop(0) if a else ''; page = int(a.pop(1)) if k in ('look', 'add') and len(a) > 2 and a[1].isdigit() else 1
    if k == 'look' and len(a) == 2: look(a[0], page, a[1])
    elif k == 'add' and len(a) >= 3: add(a[0], page, a[1], a[2:])
    elif k == 'show' and len(a) == 2: show(*a)
    elif k == 'drop' and len(a) == 3:
        d = load(a[0]); d['glyphs'][a[1]].pop(int(a[2])); d['glyphs'] = {c: v for c, v in d['glyphs'].items() if v}; json.dump(d, open(a[0], 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':')); missing(d)
    elif k == 'pack' and len(a) == 2: pack(*a)
    else: sys.exit(__doc__)
