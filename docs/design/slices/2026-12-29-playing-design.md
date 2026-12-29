# Playing films and sounds (step 59)

**Goal:** play a film or a sound inside its card, with controls.

- At the bottom of the card: play or pause, the time, a bar for the place, and a bar for the loudness. Click or drag in both bars. Space plays or pauses the chosen card, and so does the menu.
- **Nothing plays by itself.** One card plays at a time; leaving the canvas ends it.
- `playing.py`: ffmpeg gives the sound to ffplay, which plays it without a window and tells its place. Another ffmpeg gives the pictures, and each is shown when the sound is there. A film without sound follows the clock of the computer. So nothing new is installed, and a damaged file can only end those programs.
- Only files are read, as before, and the programs have limited memory. They end when the editor ends, however that happens.
- Pictures are 640 × 360, or 960 × 540 on big cards, 25 in a second.
