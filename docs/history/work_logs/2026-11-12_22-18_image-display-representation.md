# Work log: Image display representation (read-only)

- **Date:** 2026-11-12 22:18
- **Branch:** `secondary-main` (HEAD before this docs commit: `42da7af`)
- **Slice:** Image display representation (read-only, Approach B)

## Spec and approach

- Spec: `docs/superpowers/specs/2026-11-12-image-display-design.md`
- Plan: `docs/superpowers/plans/2026-11-12-image-display-representation.md`
- Read-only Image representation selectable via existing `set_representation` and shell persistence. Filesystem never written/modified; decoded pixels/textures never persisted. No new Dispatcher commands.

## Implementation summary

- **Task 1 (`bb85332`) — pure helpers:** added `workspace_shell_dpg.image_preview` for image-candidate detection, Pillow decode (raster png, jpg/jpeg, gif, webp, bmp; animated GIF rendered as static first frame), SVG best-effort render when a supported renderer is available, cover/fill UV computation (aspect-preserving crop), and clear in-card fallback lines for unavailable/unreadable/unsupported/decode-failed/SVG-no-renderer cases. Pure module kept dearpygui-free.
- **Task 2 (`f0c82b0`) — representation registration:** registered `IMAGE_SPEC` (`id="image"`, label "Image") for image-candidate file-backed files in the shell representation defaults/registry while keeping defaults unchanged; selection flows through existing `set_representation`.
- **Task 3 (`42da7af`) — adapter render/cache:** `adapter_dpg` renders Image cards via `draw_image` with cover UVs and a session image cache keyed by `(resolved_path_str, mtime_ns, file_size)`. Re-decode/re-upload only on file version change; resize/zoom recompute UVs/draw rect without re-decode. Superseded textures replaced/deleted (session-scope lifecycle). In-card fallback text shown on failure/unavailable.

## Fallbacks and scope limits

- SVG is best-effort only (render if supported renderer available; otherwise clear fallback, remains in Image representation).
- Fit is cover/fill preserving aspect ratio (crop) and reflows on resize/zoom.
- Out of scope: filesystem writes, persisted pixels/textures, new Dispatcher commands, portal UI/behavior, non-image editing features.

## Verification

- `./tasks.sh test` → **318 passed**.
- Coupling checks: no `import dearpygui`/`from dearpygui` in `workspace_core` or the specified pure `workspace_shell_dpg` modules (`image_preview.py`, `preview.py`, `scene.py`, `persistence.py`, `folder_scene.py`, `canvas_state.py`, `representation_defaults.py`); no `node_editor` usage in `workspace_shell_dpg`.
- Manual DPG UI smoke not run (environment-limited).

## Commits (feature slice)

- `1abc18a` docs: add image display representation design and plan
- `bb85332` feat(shell): add pure image decode and cover-fit helpers
- `f0c82b0` feat(shell): register image display representation
- `42da7af` feat(shell): render image representation with cached textures
