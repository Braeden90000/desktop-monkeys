# Desktop Monkeys 🐒

Six tech guys crawl around your Windows desktop like monkeys. They fall with
gravity, crawl along your taskbar, leap into the air, land on top of your open
windows and crawl across them, bump into window edges, and squat down to
scratch their heads. Grab one with the mouse and yeet him across the screen.

![preview](docs/preview.png)

## Quick start (no install)

1. Grab `DesktopMonkeys.exe` from the [latest release](../../releases/latest).
2. Double-click it. Six monkeys drop onto your desktop.
3. To quit: **right-click any monkey → "Close pets"**.

No installer, no Python needed. Windows 10/11 only. The exe is unsigned, so
SmartScreen may warn on first run — choose "More info → Run anyway".

## Controls & behavior

| Action | Result |
|---|---|
| Left-drag a monkey | Pick him up; release with speed to throw him |
| Right-click a monkey | Menu with **Close pets** (quits the app) |
| Do nothing | They crawl, jump, rest, and explore on their own |

The top edges of your open application windows act as platforms — throw a
monkey onto a window and he'll land on it and crawl along the title bar.
Window sides act as walls, and the ground is the top of your taskbar.

## Run from source

Only Pillow is needed at runtime:

```powershell
pip install pillow
python pets.py
```

## Build the exe yourself

```powershell
pip install pillow pyinstaller
pyinstaller --noconfirm --onefile --noconsole --name DesktopMonkeys --icon icon.ico --add-data "assets;assets" pets.py
```

Output lands in `dist\DesktopMonkeys.exe`.

## How the sprites were made (and how to make your own)

The characters come from AI-generated images, processed into transparent
sprite frames:

1. **Standing cutouts** — `extract.py` takes a white-background lineup photo
   (`source.png`), auto-detects each figure, and removes the background with
   [rembg](https://github.com/danielgatis/rembg) (BiRefNet model) →
   `assets/person1..6.png`.
2. **Animation frames** — each pose set is one AI-generated sprite sheet
   (6 rows = people, columns = frames, white background): crawl cycle
   (`crawl_sheet.png`), leap + tuck (`jump_sheet.png`), squat + head-scratch
   (`sit_sheet.png`). `slice_grid.py` finds every figure as a connected blob,
   clusters them into rows, strips backgrounds, and writes
   `assets/crawl1_1.png`, `assets/jump3_2.png`, etc.
3. **Scale normalization** — `normalize_scale.py` matches face size across
   pose sets so a monkey stays the same size in every animation.

To swap in your own characters:

```powershell
pip install pillow rembg onnxruntime scipy numpy

# 1. replace source.png with your own white-bg lineup, then:
python extract.py

# 2. generate pose sheets with your favorite image model (see prompts below),
#    save as crawl_sheet.png / jump_sheet.png / sit_sheet.png, then:
python slice_grid.py crawl_sheet.png crawl
python slice_grid.py jump_sheet.png jump
python slice_grid.py sit_sheet.png sit
python normalize_scale.py

# 3. rebuild (or just run pets.py)
```

Prompt template that worked well (attach your lineup image):

> Using the attached lineup photo of six people, create a sprite sheet grid:
> 6 rows, one per person, top row = leftmost person, same order downward.
> Each row has 4 frames of that person crawling on all fours like a monkey
> (bear crawl), side view facing right, one full crawl cycle. Keep each
> person's exact face, hairstyle, and clothing. Same scale in all frames,
> clear white gaps between every frame, flat pure white background.

Missing sheets are fine — the app falls back to a procedural pose built from
the standing cutout for anyone without frames.

## Files

| File | Purpose |
|---|---|
| `pets.py` | The app: physics, behaviors, window detection, rendering |
| `extract.py` | Lineup photo → standing cutouts |
| `slice_grid.py` | Sprite sheet → individual transparent frames |
| `normalize_scale.py` | Equalize body scale across pose sets |
| `assets/` | All sprite frames |
| `*_sheet.png`, `source.png` | Source images the assets were made from |

## Notes

- Pure `ctypes` + `tkinter` + Pillow at runtime — no heavy dependencies.
- Transparency uses a chroma-keyed layered window; clicks on empty areas of
  a pet's window pass through to whatever is below.
- CPU use is modest (6 frameless windows at ~30 fps). Close via the
  right-click menu, or kill `DesktopMonkeys.exe` in Task Manager.
