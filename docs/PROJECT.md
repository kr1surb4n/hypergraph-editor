# What is being made here, and why

*Written 2026-12-25 from every document in this repository. The sources are listed at the end.*

## In one paragraph

A desktop program that shows a folder as an **infinite canvas**. Files, folders, notes and whole other canvases are objects you can place, size and arrange. Each object can be **shown in many ways** (its name, its content, its picture, its properties) without becoming a different object. The files on disk stay the truth; the canvas is your arrangement of them.

It is a **perspective editor**: each window shows one perspective, and several windows together show the whole, like the views of a technical drawing.

## Why

- Tools for hypergraphs ask you to learn graph theory before you can connect two things. People understand *places* and *objects* first. A graph that grows out of a canvas you arranged yourself is one you can read.
- A file manager shows one form of a thing in one place. Real work needs the same thing seen from several places and in several forms.
- The long-term dream: build this program inside itself.

## The ideas that hold it together

| Word | Meaning |
|---|---|
| **Canvas** | The view of one folder. It is saved in that folder, in `.canvas/shell_canvas.json`. |
| **Card** | One object on a canvas: a file, a folder, a note, a portal, a link or a group. |
| **Representation** | One way to show a card: name, preview, image, properties, note. |
| **Portal** | A frame on this canvas that looks into another canvas. |
| **Link** (*proxy* in the code) | A thing from another canvas, used on this one. Same thing, own place and own look. |
| **Real copy** | A separate copy that no longer follows the original. |
| **Group** | A frame around cards on this canvas. It can fold up. It never moves a file. |
| **Command** | The only way anything changes. That is why undo works. |

## The rules

1. **One path for change.** Every change is a command. Commands can be checked, refused with a reason, undone and saved.
2. **The world is the truth.** What exists comes from the disk. The canvas stores only what you added.
3. **Your view is yours.** Moving or restyling something here never changes the original.
4. **Linked data is read-only until you say otherwise.**
5. **Nothing is lost silently.** A missing file, a broken link or a damaged save is kept and marked, never dropped.
6. **Looking writes nothing.** Opening a folder does not create files. The first real change does.
7. **New looks are added, not wired in.** A representation is registered; the core does not know file types.
8. **No node editor.** The canvas draws itself, so it never loses its shape.

9. **Real files are locked.** Moving or deleting one must first be unlocked, on that one card. (Decided 2026-12-25; built 2026-12-27.)
10. **One window shows one perspective.** This is a perspective editor. For several perspectives, like the views of a technical drawing, you open several windows and dock them side by side. Docking is the job of the window manager, never ours, so there are no split panes. Tabs are fine: a window with tabs still shows one perspective at a time. (Decided 2026-12-28.)
11. **Nothing runs by itself.** Opening a canvas never starts a program. Somebody has to choose *Run* on that card, in that window. (Built 2026-12-28; proposed by Claude, not yet confirmed by the user.)

## Not part of this

Accounts, cloud, many users at once, a sandbox for untrusted content, graph lines as the default look, games or themes.

## The two attempts

- **First** (Oct 30 – Nov 8, 2026): DearPyGUI's node editor. It worked, but it fought the infinite canvas, changes went through many doors, and there was no undo. Archived.
- **Second** (since Nov 9): a new core (`workspace_core`) and a self-drawn canvas (`workspace_shell_dpg`). This is the project.

## Where this comes from

- Why and vocabulary: `history/origins/2026-10-30-hypergraph-workbench-design.md`
- The second attempt's design: `design/foundation/00-overview.md` and its steps 0–8
- Each slice as designed: `design/slices/`; how each was built: `history/plans/`, `history/work_logs/`
- "Each window shows a different perspective of the hypergraph": `history/origins/my-last-question.md`
