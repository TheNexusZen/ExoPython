# ExoPython (`exopython`)

Write, decompile, and script Exoracer (`.exolvl`) levels in Python.

## Install

```bash
pip install exopython
# Optional Pillow support for WebP/JPEG image conversion:
pip install "exopython[image]"
```

---

## Make a Level

```python
import exopython as exo

lvl = exo.init("My First Level", bg_type="Mountains", gravity=(0.0, -74.0))

exo.CreateObj("terrain", (0, -2)).settings({"Box": (40, 2)}).pack()
exo.CreateObj("start", (-15, 0)).pack()
exo.CreateObj("finish", (15, 0)).pack()

lvl.export("my_level.exolvl")
```

---

## Add a Script & Reusable Functions

```python
import exopython as exo
from exopython import scripts as exoscript, variables as exovar

lvl = exo.init("Moving Platform")

platform = exo.CreateObj("terrain", (0, 2)).settings({"Box": (6, 1)}).pack()
count = exovar.Int("count", 0)

@exoscript.func
def flash(target: exovar.ObjectSet, color: exovar.Color = "#00F5FF"):
    return exoscript.block().set_color(target, color, duration=0.15, wait=True)

(
    exoscript.create("MoveLoop")
    .on(0)
    .repeat(5, exoscript.block()
        .move(platform, (10, 2), duration=1.0, wait=True)
        .call(flash, [platform], "#FF4D6D", wait=True)
        .move(platform, (0, 2), duration=1.0, wait=True)
        .set_var(count, count + 1)
    )
    .pack()
)

lvl.export("moving_platform.exolvl")
```

---

## Images & Patterns

Convert PNG/WebP/JPEG images into pixel-art tiles or embedded level patterns:

```python
# Pixel-art rect objects at (0, 10)
exo.CreateImage("logo.png", mode="pixel", pos=(0, 10))

# Or embed as a reusable terrain Pattern
pat = exo.CreateImage("tileset.png", mode="pattern")
exo.CreateObj("terrain", (0, -2)).settings({"Box": (20, 4), "Pattern": pat}).pack()
```

---

## Custom Audio / Music Sequencer

Convert an audio file (`.wav`, or `.mp3`/`.ogg` with `ffmpeg`) into native `PlaySound` + pitch-shifted `FloatSemitones` script actions:

```python
import exopython as exo

# Generate copy-paste Python code:
code = exo.audio_to_python("melody.wav", sound_id="blip", polyphony=2, out_py="melody_script.py")

# Or embed directly into the active level:
exo.audio_to_script("melody.wav", sound_id="blip", polyphony=2)
```

---

## Decompile, Inspect & Protect

Turn an existing `.exolvl` back into Python, inspect its binary tree, or lock down scripts:

```python
import exopython as exo

exo.decompile("my_level.exolvl", out_py="my_level.py")
lvl.export("protected.exolvl", obfuscate=True)
```

*(Private unlock keys are saved automatically in `~/.exopy_keys.txt` with owner-only permissions.)*

CLI shortcuts:

```bash
python -m exopy level.exolvl out.py --extract-assets
python -m exopy level.exolvl --inspect
python -m exopy --audio song.wav song_script.py --sound blip --polyphony 2
```

---

## Faithful Rust `exolvl` port

The package also ships a 1:1 Python port of the Rust
[`exolvl`](https://github.com/sillisia/exolvl) crate as `exopython.exolvl`.
It is a low-level, byte-for-byte compatible reader/writer for the whole
`.exolvl` format, including NovaScript actions, legacy scripts, brushes,
prefabs, patterns, and fields the library does not understand.

```python
from exopython import exolvl

level = exolvl.load("my_level.exolvl")   # handles the game's gzip
print(level.local_level.level_name)

level.local_level.level_name = "Renamed"
exolvl.save("renamed.exolvl", level)
```

Unlike the high-level `exopy` builder API, `exolvl` mirrors the Rust types
one-to-one (`Exolvl`, `LevelData`, `NovaScript`, `ActionType`, ...), which is
useful when you need exact control or want to inspect a file without
re-encoding it.

---

## License

MIT
