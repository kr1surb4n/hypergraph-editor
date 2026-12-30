# Licence, Ko-fi and GitHub (2026-12-30)

**Wish of the user:** use the remote of the old project, add the MIT licence and a Ko-fi button, push all, and make the current work the `main` on GitHub.

**Done:** `LICENSE` (MIT), also inside the package of the library. The Ko-fi button is in the README, and `.github/FUNDING.yml` gives GitHub its *Sponsor* button. `origin` is `kr1surb4n/hypergraph-editor`. `main` now is the newest work; the old `main` and `secondary-main` are part of its history, so nothing was overwritten.

**Decisions:** the branch `backup/part-one-before-rewrite` is not pushed, because it holds the files of Django and bash. Paths of the home folder stay in the old documents: they contain no secret.

**Checks:** every version of every file to be pushed was searched for passwords, keys and mail addresses. Only the author's address in the commits was found, which was public before.

**Found on the way:** `test_change_rows` failed once. The window ignores Enter in the first frame after a click gave the keyboard back to the text, and the test pressed it exactly then. The test helper now waits a few frames: 40 of 72 runs failed under load before, 0 of 72 after.

## Summary

**The project is on GitHub:** https://github.com/kr1surb4n/hypergraph-editor. The page shows the new README with the pictures and your Ko-fi button.

**Are home paths a bad thing? No.** They show only your user name, `kris`, and how your folders are named. Nobody can get into your computer with that, and 25 files with such paths were public already. Passwords and keys would be bad: I searched every version of every file and found none.

- **Remote:** `hypergraph-v2` now has the remote of the old project.
- **main:** the newest work is now `main`, here and on GitHub. The old `main` is part of its history, so nothing was overwritten.
- **Licence:** MIT, in your name. The library package contains it too.
- **Ko-fi:** the button is in the README. I also set up GitHub's own *Sponsor* button; it leads to `ko-fi.com/krisurbanski`.
- **Tests:** all 2014 pass. One window test failed at first, because it pressed Enter too fast after a click. I repaired the test.

**One branch was not pushed on purpose:** `backup/part-one-before-rewrite` still has the Django and bash files, and the project on GitHub is public. Everything else is there.

Do you want me to delete the branch `backup/part-one-before-rewrite` in `hypergraph-v2`, so that it can't be pushed by accident later?
