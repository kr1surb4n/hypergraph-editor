# Coloured code (step 31) — design

**In one sentence:** code opens in colour, with line numbers, and the editor helps with indenting.

**From the approved plan:** "switch to coloured code, with line numbers and indenting".

## What it does

- Files whose language is known open as **code**. Ordinary text and Markdown open as **plain** text. The button *Code* or *Plain* switches, also in the right-click menu, and the choice is remembered for each file until the window closes.
- **Line numbers** at the left. A click on one selects the line. The number of the line with the cursor is bright.
- **Indenting:**

| Key | What it does |
|---|---|
| Enter | the new line begins where the last one did; one step deeper after `(`, `[`, `{`, and after `:` in Python and YAML |
| Tab, Shift+Tab | one step in, one step out; with several selected lines, all of them |
| Backspace at the beginning of a line | one step out |
| `)`, `]`, `}` as the first sign of a line | one step out |
| Home | the first letter of the line, then its very beginning |

- The step is taken from the file itself: tabs, or so many spaces. The line below the text says which.

## Rules

- **Typing never waits for colours.** A helper process colours the whole text. Until it is ready the old colours move along with the words.
- **A language that takes too long** (10 seconds) is stopped, and the text goes on without colours. A fault in a language cannot harm the editor or the text.
- Up to 1 MB is coloured. Line numbers and indenting work in every size.
- Colours and line numbers are only seen; they are never written into the file.

## Approach

| Way | For | Against |
|---|---|---|
| **Pygments in a helper process (chosen)** | 500 languages, the same colours as in *Preview*; can be stopped | colours of new words come a moment later |
| Pygments in the window | simple | 0.5 s for 700 KB at each letter; a bad pattern freezes the window |
| tree-sitter | fast, and needed in step 38 anyway | one package for each language |

## Not in this step

Suggestions while typing, folding, jumping to definitions, automatic closing brackets, turning lines into comments.
