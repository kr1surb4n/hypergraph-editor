# Licence, Ko-fi and GitHub (2026-12-30)

**Wish of the user:** use the remote of the old project, add the MIT licence and a Ko-fi button, push all, and make the current work the `main` on GitHub.

**Done:** `LICENSE` (MIT), also inside the package of the library. The Ko-fi button is in the README, and `.github/FUNDING.yml` gives GitHub its *Sponsor* button. `origin` is `kr1surb4n/hypergraph-editor`. `main` now is the newest work; the old `main` and `secondary-main` are part of its history, so nothing was overwritten.

**Decisions:** the branch `backup/part-one-before-rewrite` is not pushed, because it holds the files of Django and bash. Paths of the home folder stay in the old documents: they contain no secret.

**Checks:** every version of every file to be pushed was searched for passwords, keys and mail addresses. Only the author's address in the commits was found, which was public before.

**Found on the way:** `test_change_rows` failed once. The window ignores Enter in the first frame after a click gave the keyboard back to the text, and the test pressed it exactly then. The test helper now waits a few frames: 40 of 72 runs failed under load before, 0 of 72 after.
