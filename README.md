# Handwritten notes

Give Claude or ChatGPT your homework, an answer key or typed notes, and get back a PDF that looks handwritten. It can copy a finished key or solve the problems first. You can also teach it your own handwriting from notes you already wrote.

It's free, and it runs on your own Claude or ChatGPT account.

**[Download handwritten-notes.zip](https://github.com/drodperez/handwritten-notes/raw/main/handwritten-notes.zip)** (don't unzip it)

![A dark notebook board with four solved problems in white handwriting](example.png)

## Claude

Works on free and paid accounts.

1. Go to **Settings > Capabilities** and turn on **Code execution and file creation**. It may be called **Create and edit files**.
2. Click **Plugins** in the sidebar, then **Add**, then **Upload plugin**, and pick the zip. If your sidebar says **Customize** instead, go to **Customize > Skills** and choose **Upload a skill**.
3. Start a new chat, attach your homework and say:

   > Put this in handwriting

## ChatGPT (experimental)

This is the same zip, but it hasn't been tested on ChatGPT yet.

1. Start a new chat. Attach the zip and your homework together.
2. Paste this:

   > Unzip handwritten-notes.zip, read SKILL.md and follow it. Run its scripts with Python. Put my homework in handwriting and give me the PDF.

You'll need to attach the zip in every new chat. If your account has Skills (Business, Enterprise, Healthcare and Edu plans), try uploading it there once instead.

## Use your own handwriting

Attach a page or two of notes you wrote and say:

> Learn my handwriting from these notes

A GoodNotes or Notability export works best. A clear photo works too. Letters have to be separate, so joined cursive won't work.

It will give you a new zip with your handwriting saved in it. Use that one from then on. Any letter it didn't find comes from the built-in handwriting, so send another page if you notice some are missing.

Only use your own notes for this, never someone else's writing or a signature.

## Good to know

- AI gets things wrong. Check the numbers before you turn anything in or study from it.
- Follow your class rules. If an assignment has to be written by hand, or your class doesn't allow AI, don't use this for it.
- Every homework uses some of your Claude or ChatGPT limit. Long ones use more.

## What you can ask for

- "Make it normal pages instead of a board"
- "Use white paper"
- "Show more steps on 3"
- "Just copy it, don't solve anything"

A few symbols are based on Playpen Sans, used under the SIL Open Font License. The license is in `handwritten-notes/assets/fonts`.
