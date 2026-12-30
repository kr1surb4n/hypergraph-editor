# README for GitHub and the pictures from the making (2026-12-30)

**Wish of the user:** keep all pictures made during the work in the project, make a README for GitHub with them and a description, and say whether there is a remote for GitHub.

**Done:** 133 screenshots are in `docs/pictures/making/`, with captions on one page. 18 pictures cut from them, and one overview, are in `docs/pictures/readme/`. `README.md` is new.

**Decisions:** copies, test files and pictures of other projects were left out. The names of disks, the path of the home folder and the name and address of a stranger are covered.

**Checks:** all pictures were looked at. The README was turned into a page and looked at. The example of the library was run. `tests/unit/test_readme.py` fails when a link leads nowhere.

**Open:** no remote, no licence. Work logs and plans contain the path of the home folder.

## Summary

**The new `README.md` is ready for GitHub, and all pictures from the making are in the project.** Have a look at both: `README.md` and `docs/pictures/making/README.md`.

**Is GitHub set up as a remote? No.** `hypergraph-v2` has no remote at all. Only the original project has one: `kr1surb4n/hypergraph-editor` on GitHub.

- **README:** what the project is, how to start it, 18 pictures of what it can do, what keeps files safe, and the library.
- **Pictures:** 133 screenshots in order, each with a caption (12 MB). I left out copies and test files.
- **Covered with grey boxes:** the names of your disks, the path of your home folder, and a stranger's name and mail address.
- **Tests:** all 2014 pass. New ones check that every link and picture on both pages exists.

**Before you publish, know this:**
1. The work logs and old plans contain your home folder's path (41 files) and quote your messages to me.
2. Your email address is in every commit.
3. There is no licence yet. Without one, others may look at the code but not reuse it. MIT is a simple choice if you want to allow that.

I recommend using the GitHub project you already have. `hypergraph-v2` continues the same history, so it fits there as a new branch, and nothing that is there now changes. I can't see from here whether that project is public. If it is, decide about point 1 first.

Do you want me to add `kr1surb4n/hypergraph-editor` as the remote of `hypergraph-v2` and push only the branch `part-one` to it?
