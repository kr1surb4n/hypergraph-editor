# The graph perspective — 2026-12-28

**Asked:** step 11.

1. A relation can point at a relation. Circles are kept in the file but not shown.
2. G shows the relations as a graph in the same window. Its places are saved separately (`graph` on a card), the perspective is not.
3. *Most connected* lists the things with the most relations.
4. HIF export and import.

**Checked beyond the tests:** every exported file passed the official JSON schema. All example files of the HIF repository were tried: valid ones come in, records without a usable name, direction or weight are refused with a reason. Fields the format does not know are ignored, not refused. `email-enron.json` (11,033 things) is over the limit of 5,000.

**Found on the way**

- 1,000 things with 1,500 random relations took 8 s to arrange; keeping a free passage for every long arrow was the cause. Tangled nets now do without: 0.06 s.
- Real data has long names. Words on arrows are cut at 40 letters, and far out they shrink instead of covering cards.
- A file exported a moment ago was not offered for import; the list now comes from the disk.

## Summary, 2026-12-28 00:43: Hypergraph: step 11, the graph perspective, is done

Step 11 is done. Press G and the window shows your relations as a graph. G goes back.

cd /home/kris/00___Castle/70__WorkShops/hypergraph-v2 && ./tasks.sh run ~/some/folder

What works now:
1. Graph: only related things are shown, and it reads from left to right: subject, word, objects. You can drag things there; their places on the canvas stay as they are. Right-click an empty place, "Tidy up", and it arranges itself again.
2. A relation about a relation: choose a card, Ctrl+click the word of a relation, press R. For example: "note doubts (water.py depends on pump.py)".
3. Most connected: right-click an empty place. It lists what has the most relations; a click goes there.
4. Export and import in HIF, the common format of hypergraph programs. Same menu.

Good to know:
- One window still shows one perspective. To see canvas and graph side by side you would open the app twice, but two windows on the same folder do not share changes yet (step 15).
- Groups, sizes and levels belong to the canvas; the graph refuses them and says why.
- A relation needs two ends, so import leaves out edges with only one node and says how many.
- A very tangled graph (over 100 things) is still hard to read. Find and Most connected help there.

All 674 tests pass and everything is committed. Exported files also passed the official HIF validator, and I tried the real data sets from the HIF project: five came in, and the sixth, with 11,033 things, is over my limit of 5,000 and was refused with that reason. 43 of 74 features work now.

"Saved arrangements" is marked as dropped, as you said.

Next: open a folder with a few relations and press G. If you like it, say "build new window" for "Open in new window" on folders and portals.
