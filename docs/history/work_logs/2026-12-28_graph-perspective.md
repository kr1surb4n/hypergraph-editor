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
