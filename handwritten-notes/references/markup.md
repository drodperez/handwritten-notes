# Full markup reference

## Contents
Math commands, Lines and blocks, Sketches, Plots, Fixing layout

## Math commands

| Write | Get |
| --- | --- |
| `\frac{a}{b}` `\sqrt{x}` `\sqrt[3]{x}` | stacked fraction, root with a bar, cube root |
| `x^2` `e^{-2t}` `S_ut` `τ_{yx}` `u_{max}^2` | exponents and subscripts, stacked when both are there |
| `\int_0^h` `\oint` `\sum_{i=1}^{n}` `\prod` `\lim_{t→∞}` | big operators with limits |
| `\dot{x}` `\ddot{x}` `\bar{x}` `\hat{x}` `\vec{F}` `\u{x}` | accents and underline |
| `\begin{cases}a, & x < 0 \\ b, & x ≥ 0\end{cases}` | piecewise brace (all on one line) |
| `\begin{bmatrix}1 & 0 \\ 0 & 1\end{bmatrix}` | matrix; also `pmatrix` and `vmatrix` (determinant) |
| `\underbrace{...}{local}` | brace with a label under it |
| `3[2τ - \frac{τ^2}{2}]_0^2` | brackets grow by themselves around tall content |
| `**x**` `\boxed{x}` `\circled{x}` | green underline (wraps with long sentences), green box, green filled oval |
| `\frac{t^3}{3}|_0^2` | evaluation bar as tall as the fraction |
| `\red{x}` `\blue{x}` `\green{x}` `\orange{x}` `\dim{x}` | coloured ink |
| `✓` `✗` `→` `⇒` `≈` `∝` `∠` `∇` `∂` `∞` `°` | typed directly |

An unknown command stops the script with a message, so nothing is dropped quietly.

## Lines and blocks

- A line starting with `=` or `≈` lines up under the `=` of the equation above it.
- Leading spaces indent a line (two spaces per step). Blank lines add a small gap.
- Tables: `| a | b |`, first row is the header. Wide tables shrink to fit. Escape a bar in a cell as `\|`.

## Sketches

```
```sketch 220 120 right
fixed 20 60 50
spring 20 60 110 60 "k"
rect 110 40 45 40 "m"
arrow 155 60 190 60 "F"
```
```

The two numbers are width and height in text units (a board column is about 420 wide, text is about 15 tall). Origin is bottom left, y goes up. `right` places it beside the next lines. Add a colour word (`green red blue orange yellow dim`) or `dashed` to any command. Labels go in quotes and can hold math.

| Command | Draws |
| --- | --- |
| `line x0 y0 x1 y1` | line |
| `arrow x0 y0 x1 y1 "F" [tail]` | arrow, label past the head, or at the tail |
| `dim x0 y0 x1 y1 "L"` | dimension with both ends marked |
| `rect x y w h "m" [fill]` `circle x y r "A" [fill]` | shapes |
| `arc x y r a0 a1` `moment x y r cw\|ccw "M"` | arc in degrees, moment arrow |
| `curve x,y x,y x,y` `poly x,y x,y` | smooth curve, straight segments |
| `dot x y "A"` `text x y "words" [left\|right]` | point, label |
| `pin x y` `roller x y` `fixed x y height [right]` | supports (x y is the contact point; hatching on the left unless `right`) |
| `load x0 x1 y height "w"` | distributed load pointing down onto y |
| `spring` `damper` `resistor` `inductor` `capacitor` `source` + `x0 y0 x1 y1 "label"` | mechanical and circuit parts |

## Plots

```
```plot 400 190
x 0 6 1 "Time (s)"
y 0 1.5 0.5 "Angle (rad)"
func "1-1.25*exp(-2*x)+0.25*exp(-10*x)" blue "A: co-contracted"
func "6-1.5*x^2" from -2 to 0 green
data 0,0 1,2 3,2 red "measured"
stem 0,0.5 1,0.6 3,0.2
hline 1 dashed dim
```
```

Axis lines are `min max step "label"`. `func` takes `x` or `t` with sin, cos, exp, sqrt, ln and so on; repeat it with `from a to b` for piecewise curves. `data` joins points, `points` only marks them, `stem` draws spectrum lines. Take curves from the source's equation, not by eye, and check peaks and end values against the source.

## Fixing layout

- Problem too long for one cell: it continues in the next one. Split it yourself if that reads badly.
- Line breaks in a bad spot: put the rest on its own line starting with `=`.
- Sketch labels touching: widen the sketch or move the label with `text`.
- Text feels small: set `--size 17` and accept another board.
