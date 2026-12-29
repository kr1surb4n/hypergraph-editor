# A demo project (step 63)

**Goal:** see every feature at work, each in a folder of its own, with real source code to take apart.

- `./tasks.sh demo` builds `demo/` in the project once and opens it. `./tasks.sh demo --fresh` builds it anew; the old one is only moved aside.
- The files are in `examples/demo/`. `examples/build_demo.py` copies them, makes the database, the film and the sound, and arranges the canvases with the same commands as the editor. So the demo cannot show what does not exist.
- `demo/` is not in the repository, so playing with it changes nothing there.
- A test builds the demo, runs its commands and looks up every menu entry that its notes name.
- The first canvas has a link to every other one. Each canvas begins with a note that says what to try.
- Real code: small programs in C++, Java and Rust. Parts of Django and bash are downloaded by the user, see `2026-12-29-get-sources-design.md`.
- Building runs none of the commands on the canvases. They wait for *Run*.
