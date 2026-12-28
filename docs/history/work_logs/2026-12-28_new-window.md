# Open in new window — 2026-12-28

**Asked:** step 17 for folders and portals.

- Each window is a program of its own (`windows.py`), so closing or crashing one leaves the others alone. A window that ends with an error is reported in the one that opened it.
- Changes are saved before the new window opens. The folder that is already shown in this window is refused, because two windows on one canvas do not share changes before step 15.
- Every window title now names its folder and perspective.

## Summary, 2026-12-28 00:21: Hypergraph: one window, one perspective; step 17 planned

Written down, so it won't get lost. Nothing is built yet.

- As a rule of the project (docs/PROJECT.md, rule 10): this is a perspective editor, one window shows one perspective, and docking windows is the window manager's job. So no tabs and no split panes in our app.
- As the last step of the plan (docs/ROADMAP.md, step 17): right-click a folder or a group, "Open in new window".

I crossed two old features off the list, because they are now the window manager's job: folders in tabs, and saved arrangements of views.

What I noticed for step 17:
- Folders are easy. Each folder is its own canvas, so two windows don't get in each other's way. This part could be built right now.
- Groups need step 15 first. A group lives on the same canvas as the window it came from, so both windows would change the same saved canvas. Today they would not see each other's changes, and the last one to save wins; the other version is only kept as a backup file. Step 15 makes them share changes.
- Portals: you weren't sure. I suggest yes: it opens the folder the portal looks into. It is the same work as for folders.

It is committed as shown in the git log of hypergraph-v2.

I recommend building the folder and portal part now, because it already gives you several perspectives side by side, and leaving groups at the end.

Should I build "Open in new window" for folders and portals now, before step 11?

## Summary, 2026-12-28 00:28: Hypergraph: tabs stay, what saved arrangements meant

Tabs are back in the plan. Removing them was my mistake: a window with tabs still shows one perspective at a time, so it fits your rule. Committed as 71aa963, not built yet.

What "saved arrangements of views" meant: it comes from the very first design (October 30). There, one window was split into several panes, and you could save a layout under a name. Example: "debugging" = canvas on the left, table on the right, these two groups open. The layout was saved inside the folder, so it travelled with the folder to another computer.

With your idea, one window per perspective, the split panes are gone, and your window manager places the windows. What could still be useful is a smaller version: save a set under a name, such as "debugging" = these three folders, each in its own window, each at its own zoom and place. One click opens them all again. Where the windows sit on the screen stays the window manager's job.

I marked it as undecided in docs/FEATURES.md. I suggest deciding after you have used several windows for a while.

Next: say "build new window" and I make "Open in new window" for folders and portals. Tabs can come right after.

## Summary, 2026-12-28 01:06: Hypergraph: open in new window

"Open in new window" works. Right-click a folder or a portal and choose it.

cd /home/kris/00___Castle/70__WorkShops/hypergraph-v2 && ./tasks.sh run ~/some/folder

- A portal opens the folder it looks into.
- Every window is named after its folder, for example "garden · graph — Hypergraph Workspace", so you can tell docked windows apart.
- Each window has its own perspective, undo and trail. Closing one leaves the others open.
- What you change in one window shows in the portals, links and relations of the others within about a second.

One limit: do not work on the same folder in two windows yet. They do not share changes; the last one to save wins, and the other version is kept aside in .canvas. The menu refuses to open the folder this window already shows, but it cannot notice a folder that is open in some other window.

So canvas and graph of the same folder side by side, and groups in their own window, still need step 15 (windows share their changes).

All 685 tests pass and it is committed. 43 of 74 features work now; this one counts as partly done until groups work too.

Next: try it on a real folder. To go on, say "start step 15". I suggest it before step 12, because it is what makes your idea of several perspectives side by side complete.
