---
name: handwritten-notes
description: Turn homework, an answer key or typed notes into a PDF that looks handwritten, on a dark notebook board or on paper. Works from a finished key (copies it) or from a sheet with only questions (solves them, then writes them up). Can also learn the user's own handwriting from notes they already wrote. Use when someone asks for a handwritten version, handwritten notes, a GoodNotes look, "put this in handwriting", or "use my handwriting".
---

# Handwritten notes

Typed file or photos in, handwritten-looking PDF out. Everything runs from this folder with Python; nothing is downloaded.

If this folder arrived as a zip in the chat, unzip it first and run the commands below from inside it.

## Pick what to do

Decide from the file and do not ask unless it is unclear.

- **Copy:** it has worked solutions, a key or notes. Transcribe it, shortened (see How the page reads).
- **Solve:** it has only questions. Solve everything first, then write it up.
- **Mixed:** copy the solved parts, solve the rest, and say which ones you solved.
- **Learn handwriting:** they want their own handwriting. See the last section.

If they say "just copy it", solve nothing. If they ask for an exact copy, do not shorten.

## Steps

1. Read the whole source, figures included. Turn PDF pages into images and look at them; text extraction scrambles fractions, matrices and exponents.
2. Write `notes.txt` in the markup below. Read `references/markup.md` when there is a sketch, graph, matrix or piecewise function.
3. Run `python3 scripts/build.py notes.txt "Homework 1.pdf"`. It needs only `reportlab`.
4. Turn every page of the result into an image and look at it. Compare each number, sign, exponent and unit with the source. Fix any WARNING the script printed.
5. Give them the PDF. In the reply, list the final answers, any assumption, and anything in the source that looks wrong.

## Solving

1. Zoom in on every question and figure. Axis labels, arrowheads, units, signs and a π inside a cosine are easy to misread, and each one changes the answer.
2. Use the method the sheet points to and answer every part.
3. Check each result before writing it up: run the numbers in Python, and check derivations a second way. Keep the checking off the page.
4. If a value is missing or the wording allows two readings, take the most likely one, write the assumption in the work in a few words, and tell them how the answer would change. Never invent a given value.
5. Leave anything that needs their own data or opinion to them, and say so.

## How the page reads

Like a student's own notes: all of the math, few words.

- One `## N` per problem, in the order of the sheet. Keep that order in every later change, and change only the problem they asked about.
- Do not restate the question or the given values.
- Each step is equation, then numbers, then answer: `V = \frac{Q}{A} = \frac{3e-7}{2e-6} = **0.15 m/s**`
- Box final answers with `\boxed{...}` and underline smaller results with `**...**`.
- When a question wants words (which one, why, explain), write one or two short plain sentences on their own line and underline all of it with `**...**`.
- Put only the work on the page. No side comments, tips, or "check:" lines unless the problem asks for a check.
- Write `9e-5`, not `9.0 × 10^{-5}`. Never round the source's own numbers.
- Short words are fine: `@` for at, `w/` for with, `&` for and, `⇒` for so.

## Markup

```
## 3
a) ΔP = 14 - 11.6 = 2.4 kPa
Q = \frac{ΔP}{R} = \frac{2.4}{8e6} = \boxed{3e-7 m^3/s}
b) **Flow goes from high to low pressure, so the gradient is negative**
---
(3b)
| x (m) | P (kPa) |
| 0 | 14 |
```

- Math is LaTeX-like and can sit in any line, with no `$` signs: `\frac{}{}` `\sqrt{}` `\int_0^h` `\sum_{i=1}^{n}` `\lim_{t→∞}` `\dot{x}` `\vec{F}`. Type Greek directly or as `\sigma`.
- Use braces for longer subscripts and when another letter follows: `τ_{yx}`, `τ_{w}bh`.
- Use `\frac` for division in equations. Keep `/` for units and short ratios like `h/2`. Put a plain space before a unit: `\boxed{4.5 cm}`.
- A line starting with `=` lines up under the `=` above it. `---` draws a line before a related part. `- item` is a bullet.

## Options

- `--layout board` (default) is a square dark page with two columns of circled problem numbers. `--layout page` makes Letter pages with `# Title` and underlined headings, better for study notes.
- `--paper white`, `--lines ruled|grid|dots`, `--size N`, `--messy N` (0 is neat, 0.55 is the default), `--seed N` for a different variation.
- `--hand FILE.json` uses a saved handwriting and `--hand builtin` uses the one that comes with this skill. Without it, `assets/my_hand.json` is used when it exists.

## Learning their own handwriting

They can upload notes they already wrote: a GoodNotes or Notability export, a scan, or a clear photo. Dark and light paper both work, and one full page is a good start. Needs `opencv` and `numpy`.

1. `python3 scripts/my_hand.py look notes.pdf 2 look` numbers the pen marks on page 2 and saves `look-1.png`, `look-2.png` and so on. Open the first few.
2. Match numbers to characters. Use only clean letters that stand alone, and join pieces with `+`, such as an i and its dot:
   `python3 scripts/my_hand.py add notes.pdf 2 my_hand.json "L4 1:b 2:a 3:l" "L5 6+7:i 8:o"`
   Skip letters that touch, scribbles, and anything that could be read as another character. Aim for two or three of each common letter, plus every digit. Get the rest from other pages or files.
3. `python3 scripts/my_hand.py show my_hand.json letters.png`, then look at it. Remove bad ones with `drop my_hand.json a 6`. Numbers above a letter shift down after each drop.
4. Build something with `--hand my_hand.json` and show them. Characters they have not written yet come from the built-in handwriting. Tell them which ones are missing; they can write those once and upload the page.
5. Files in a chat do not last, so finish with `python3 scripts/my_hand.py pack my_hand.json handwritten-notes.zip` and give them that zip. It is this same skill with their handwriting set as the default. They upload it in place of the old one.

Joined cursive cannot be split into letters. Say so, and ask for a page with the letters printed apart.

## Rules

- The content stays exactly right. If the source has a mistake, point it out instead of copying or fixing it silently.
- Learn handwriting only from the user's own notes. Never copy another person's handwriting and never make a signature.
- Do not solve a quiz or exam that is being taken now. Offer to help them study instead.
- The result is a rendering. Do not present it as written by hand where a class or form requires that.
