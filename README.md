# Fallout: Brotherhood of Steel — native PC port

**Static recompilation of Fallout: Brotherhood of Steel (Xbox, 2004) into a native
Windows executable.** No emulator: the x86 in `default.xbe` is translated to C,
compiled, and linked against the [xboxrecomp](https://github.com/sp00nznet/xboxrecomp)
runtime, which stands in for the Xbox kernel, the NV2A GPU, the APU and USB. The
game shipped on Xbox and PS2 only; there was never a PC version.

![Main menu, 16:9, rendered at 3x with 4x MSAA](docs/images/main-menu-en.jpg)

> **Fork.** [pumorizzz/falloutbos-recomp](https://github.com/pumorizzz/falloutbos-recomp),
> forked from [sp00nznet/falloutbos-recomp](https://github.com/sp00nznet/falloutbos-recomp);
> the original port and the xboxrecomp toolkit are by
> [sp00nznet](https://github.com/sp00nznet). It builds against the toolkit fork
> [pumorizzz/xboxrecomp](https://github.com/pumorizzz/xboxrecomp), branch `gpu-rastr`.
>
> **No game code or data is in this repository.** You need your own disc image; the
> C is generated from it on your machine and never distributed.

## Highlights

| | |
|---|---|
| **Direct3D 11 rendering** | The NV2A's work is drawn on the GPU, register combiners in pixel shaders compiled with the build, presented from a swapchain. Capped at 60 fps, which it holds at 6x5 + MSAA 2 by Ruby's bar (RTX 3080 Ti). The game's logic stays at 60 under any frame limit (45, 30, a Steam Deck's or the driver's): only fewer frames are shown, and those not shown are not drawn. |
| **16:9, up to 4K** | Nemesis2000's widescreen patch mapped onto the USA disc, 16:9, 16:10 or 4:3 chosen in the launcher; the GPU renders at up to 4x the game's resolution (6x5 at 16:10) with SSAA up to 4x and MSAA up to 8x; borderless full screen on F11. |
| **Russian translation** | Every line of dialogue, quest, menu and hint, item names, and Cyrillic drawn into the game's own fonts. English or Russian is picked in the launcher. |
| **Launcher** | `bin\FalloutLauncher.exe`: aspect, resolution, SSAA, MSAA, picture size, full screen, frame-rate limit, language. |
| **Pad or keyboard** | XInput pads (Xbox 360/One) through the game's own USB stack; full keyboard mapping. |
| **Checked** | Frame by frame against a PS2 playthrough; `boot_check` 9/9 from power-on to Carbon; 0 faults, 0 unresolved calls. |

## Screenshots

| | |
|:---:|:---:|
| ![Main menu in Russian](docs/images/main-menu-ru.jpg) | ![Character select in Russian](docs/images/character-select-ru.jpg) |
| The main menu in Russian | Character select |
| ![First quest in Carbon](docs/images/carbon-quest-ru.jpg) | ![Main menu in English](docs/images/main-menu-en.jpg) |
| Carbon, the first quest | The original English |

*Live captures of the current build (1280x720 here), rendered at 3x with 4x MSAA.*

## Quick start

You need your own **Fallout: Brotherhood of Steel (USA)** disc image (`.iso`).

1. **Download** this repository ([ZIP](https://github.com/pumorizzz/falloutbos-recomp/archive/refs/heads/main.zip)
   or `git clone`) and unpack it.
2. **Run `Setup.cmd`.** It checks for Python, Git, CMake and the Visual Studio C++
   build tools and **asks before installing** anything missing. Then it finds your
   disc image (or asks for it), unpacks it, generates the C
   and builds (16:9, 16:10 or 4:3 is picked later, in the launcher). About 10-20 minutes the first time, most of it the build. If it stops,
   it says why in one sentence (details in `setup.log`); run it again to resume. Run it again after an update (`git pull`) as well: it builds only what changed (close the game and the launcher first).
3. **Run `bin\FalloutLauncher.exe`**, pick the settings, press **Play**. The choice is
   kept in `bin\launcher.ini`, and the game's messages go to `fobos.log`.
   `Play.cmd` starts the game with the defaults instead.

### Controls

| Pad | Keyboard |
|---|---|
| Left stick | WASD or keypad 8 / 4 / 2 / 6 |
| Right stick | IJKL |
| D-pad (inventory tabs) | arrow keys |
| A, B, X, Y | Z, X, C, V |
| White, Black | Q, E |
| Start, Back | Enter, Backspace |
| Triggers | 1, 3 |
| Left / right stick click | Shift / Ctrl |

**F11** toggles full screen. **F8** records your input into `saves\pad_path.txt`
(press again to stop), **F10** plays it back from where you stand.

## Russian translation

In Git Bash, in the game's folder (right-click it, *Open Git Bash here*; Git for
Windows, which `Setup.cmd` installs, brings it):

```bash
py -3 -m pip install pillow
py -3 tools/russian.py apply
./regen.sh --disasm
cmake --build build-msvc --config Release
```

Then choose **Русский** under *Language* in the launcher. **English is the
launcher's default**; the first `apply` leaves the Russian set in place, so
`Play.cmd` runs in Russian until the launcher has been started with English; a
later `apply` keeps whichever language is in place.
Switching back and forth needs no rebuild.

- **Text:** all of `gtext.sdb` (dialogue, quests, menus, hints, subtitles), the
  display names in `global.sdb` / `deftexte.sdb` (items, armour, weapons,
  characters) and in each level's own `resx\c*\<LEVEL>\<LEVEL>.sdb` (enemies,
  people, objects), and the strings inside the XBE: the inventory's labels
  (`Experience:`, `Cost: %d`, `No Items`...), the loading screen's
  `Loading...`, the level-up prompt and the disc error. The translation is kept
  in `tools/ru/`.
- **Movie subtitles:** the narration of the intro, the chapter movies, the
  trailer and the countdown, and the English on screen in them (the Eliot
  quotes, the chapter titles), are subtitled in Russian, white at the bottom in
  the game's own font; songs are not. The cues are in `tools/ru/movies.tsv`
  (transcribed with Whisper), `apply` puts them into `gtext.sdb` of the Russian
  set, and the port draws them over the playing movie, so English plays
  without them. The movies on the disc the game never plays are added to
  Extras (Russian set only): "Трейлер", "Вступление Fallout 1", "Ядерная
  Хроника" and "Клип Skinlab 2".
- **Credits:** each heading and role (and the thanks) gets a Russian line under
  the English one, like subtitles; names, songs and labels stay as they are. The
  credits table in the XBE cannot grow, so the Russian lines take the place of
  some blank spacer lines, and their text goes into the XBE's dashboard title
  image (`$$XTIMAGE`), which the game only copies into its save folder.
- **Encoding:** several of the game's paths are 8-bit (item names in
  "Pick up %s", the XBE's own strings, save names), so the text goes in as cp1251
  code points rather than U+04xx, and the fonts draw those codes with Cyrillic.
  `я` uses 0x9F, not cp1251's 0xFF: the player's name passes through a path that
  reads 0xFF as -1, and Nadia's model fell apart. Level names are translated too:
  a save takes the level's name through bytes and back (low byte, then `movzx`),
  which a cp1251 code point survives; the save list keeps 32 bytes of a name (minus the NUL and the " N" suffix), so a
  level name has at most 28 characters (`test_russian.py` H6).
- **Fonts:** 71 glyphs (А–я, Ё, ё, « » – — №) are added to the game's three fonts
  inside `sfx.clp`. They are drawn from PT Sans (SIL OFL, `tools/ru/fonts`) in the
  fonts' own style, with the same white face and 1 px outline.
- **Code fixes:** the game's wide `sprintf` (0x72D20) kept only the low byte of a
  format string's own characters, and its 8-bit-to-wide copies (the `%s` of
  "Pick up %s" among them) widened with a sign, so a byte ≥ 0x80 turned into a
  glyph index and the prompt was cut to "...". Ten 4-byte sites in `default.xbe`,
  each checked against the original; that is why the regenerate-and-build step is
  needed.
- **Both languages stay installed.** Every `.sdb` has `.sdb.en` (the disc's
  file), `.sdb.en4` (the same English with every string on 4 bytes, which is what
  the launcher's English copies: the talk prompt reads the name through a float)
  and `.sdb.ru` side by side, and `default.xbe` has `.en` and `.ru` (the same
  code, the XBE's strings in either language); before each start the launcher
  copies the chosen `.sdb` set into place and sets only those strings in `default.xbe`, so the
  code in it (16:9 or 4:3) stays as it is.
- **Stays English:** the folder name of each level
  (`TUTORIAL` is a path), the compass letters (N/S/E/W), the drive name on the
  save screen, text drawn into textures, the songs in the movies, and the
  credits' names, songs and music rights.

`py -3 tools/russian.py status` reports what is installed, and `revert` restores
the original files. Formats and internals are documented in the script's header.

## Steam Deck

`tools\package.ps1` builds a folder that runs on the Deck by itself once
`fobos.exe` is added to Steam as a non-Steam game under Proton -- no launcher,
no variables:

```powershell
powershell -ExecutionPolicy Bypass -File tools\package.ps1            # dist\fbos-deck
powershell -ExecutionPolicy Bypass -File tools\package.ps1 -DryRun    # what it would do
```

It builds `fobos.exe` in `build-dist` with `-DFBOS_STATIC_CRT=ON` (the C runtime
linked in; `d3dcompiler_47` and Media Foundation loaded only if ever used), and
puts beside it `fobos.ini` (1280x800 at 16:10, the GPU at 1x with MSAA 2x,
frame skip `auto`, 6 vertex threads), `README-SteamDeck.txt` (the steps on the Deck), a copy of
your `game\` -- in Russian with the movie subtitles by default (`-Lang ru`:
`tools\russian.py apply` on the copy; `-Lang en`: the English text as the
launcher's English sets it, the `.sdb.en4` set with every string on 4 bytes
where `russian.py apply` made one, and the XBE's English strings) -- and an empty
`saves\` (`-WithSaves` copies your saves and settings, `saves\UDATA\49500008`,
and the title data, `saves\TDATA\49500008`, and nothing else -- a two-player save is left out and named, the game will not load it with one pad; the game makes
its disk images itself). `-Scale 2` renders at 2x, `-Pdb` adds the
symbols for `FBOS_PROFILE` (`fobos.pdb`, `fobos.map`). Your own `game\` is never written. The folder is a
personal copy of your game data for your own device; `dist\` is not in git.

The Russian kit needs the code fixes of `tools\russian.py` in the exe itself:
the copy's `apply` changes only the data, and the code that runs is the C
generated from your own `game\default.xbe`. With `-Lang ru` `package.ps1`
looks for `FBOS-RU-CODE-FIXES 10/10` in the exe it built, as the launcher
does in `bin\fobos.exe`, and stops before copying anything without it
(`-DryRun` checks what the next build would carry, `gen\`). Run
`py -3 tools/russian.py apply` and `./regen.sh --disasm` in Git Bash first, or
make an English kit (`-Lang en`).

On the Deck the game's logic runs at 60 whatever the Performance frame limit
(45, 40, 30 ...): the limit only drops frames from the screen. If the Deck
cannot keep 60 even so, the game itself runs slower -- `fobos.log` beside the
exe says how many frames it flipped and showed.

## Status

**Playable from power-on through the Tutorial and Carbon**, saving to the hard disk
as it goes; later chapters have not been played through (a save converted from
the PS2 version loads, Vault Lab 4).

| Stage | State |
|---|---|
| XBE | parsed: entry `0x0009547C`, 28 sections, 122 kernel imports, XDK 5558 |
| Codegen | 3,888 functions, 543k lines of C, 1 unresolved call target (`0x00662F20`, bytes in a data area decoded as code; never reached) |
| Kernel | 122/122 imports resolved |
| Graphics | Direct3D 11, or the CPU rasteriser (`RECOMP_GPU_RASTER=0`) |
| Audio, video | DirectSound through the APU; Bink movies |
| Input | the title's own USB stack drives the modelled pad |
| Tutorial | played through, matches the PS2 reference |
| Carbon | played, matches the PS2 reference |
| Saves | `saves\UDATA\49500008` |

How it boots, and what that took, is in [docs/boot.md](docs/boot.md).

## Building by hand

These are the commands `Setup.cmd` runs.

**Prerequisites:** Windows 10/11 x64; Python 3.10+ with `capstone`
(`py -3 -m pip install capstone`); Git for Windows (it provides `bash`); CMake 3.20+;
Visual Studio 2022 or its Build Tools with the C++ workload. Use `py -3`, not
`python` (the Microsoft Store alias is not a real install).

```bash
# 1. this repository and the toolkit
git clone https://github.com/pumorizzz/falloutbos-recomp falloutbos
cd falloutbos
git clone --branch gpu-rastr https://github.com/pumorizzz/xboxrecomp deps/xboxrecomp

# 2. your disc, as it is (16:9, 16:10 or 4:3 is picked at start: FBOS_ASPECT, the launcher's Aspect)
(cd deps/xboxrecomp && py -3 -m tools.xiso unpack "/path/to/Fallout - Brotherhood of Steel (USA).iso" -o ../../game)

# 3. generate the C (about 3 minutes)
RECOMP=deps/xboxrecomp ./regen.sh --disasm

# 4. build: bin/fobos.exe and bin/FalloutLauncher.exe
cmake -S . -B build-msvc -A x64 -DXBOXRECOMP_DIR=deps/xboxrecomp
cmake --build build-msvc --config Release
```

Both XBE patches (`widescreen.py`, `russian.py`) check every site against its
original bytes and refuse another disc revision. After `russian.py`, regenerate and
build again. The port does not need `widescreen.py apply`: `tools/aspect.py`
generates the C from a copy with the widescreen sites at 4:3 and reads them from a
table filled at start, so a patched or an unpatched disc gives the same C; the patch
stays for a `default.xbe` meant for an Xbox or an emulator. Each touches only its own
sites: `widescreen.py revert` puts back the 4:3 bytes and leaves the Russian fixes,
and the launcher's language switch changes only the XBE's strings, so either order
works.

`cmake --build` re-runs `./regen.sh` by itself when the C is out of date: the
toolkit's code generator, `tools/aspect.py` or `tools/widescreen.py` is newer
than the last regen, or `src/game/recomp/recomp_manual.c` replaces, hooks or
names other functions than the last regen saw (`gen/.manual_scan`; an edit
inside a function's body does not count). It also runs it on a fresh clone with
no generated C yet when `game/default.xbe` is there (`-DFBOS_AUTO_REGEN=OFF`
turns all of this off). A patch of the XBE's code (`russian.py apply`) is not
noticed: run `./regen.sh --disasm` after it.

## Settings

The launcher and `Play.cmd` set these; `bin\fobos.exe` reads them from the
environment.

| Variable | Effect |
|---|---|
| `RECOMP_GPU_RASTER=1` \| `warp` \| `compare` \| `0` | draw on the GPU (WARP if there is no hardware adapter), on WARP, on both paths with a difference report per flip, or on the CPU |
| `RECOMP_GPU_RASTER_SCALE=<n>` \| `<x>x<y>` | render resolution as a multiple of 640x480 (1-8 each way; the launcher offers 1x-4x, `4x3` -- 2560x1440, pixel for pixel at 16:9 -- when Aspect is 16:9, and `6x5` -- 3840x2400, pixel for pixel at 16:10 -- when Aspect is 16:10) |
| `FBOS_ASPECT=16:9` \| `16:10` \| `4:3` | the picture the game draws: 16:9 (the default, also when unset), 16:10, or the original 4:3; the launcher's Aspect sets it, and the window's display aspect follows it |
| `RECOMP_GPU_RASTER_SSAA=<n>` | supersampling: the GPU draws n times the render resolution each way (2-4) and averages each n x n block down to it before the picture is scaled to the window; scale x n is at most 8 a side (n is lowered otherwise) |
| `RECOMP_GPU_RASTER_MSAA=<n>` | 2, 4 or 8 samples, with or without SSAA |
| `RECOMP_FB_SIZE=<w>x<h>` | the picture's size; the window fits it to the screen; the launcher offers 16:10 sizes at Aspect 16:10 |
| `RECOMP_FB_FULLSCREEN=1` | start in borderless full screen (F11 toggles) |
| `RECOMP_FB_ASPECT=<n>:<d>` | display aspect; follows `FBOS_ASPECT`, this overrides it |
| `RECOMP_FPS_LIMIT=<hz>` | frame-rate cap: 60 by default, above 60 counts as 60; `0` lifts it (menus then misbehave). On the GPU path below 60 the game still runs at 60 and that many frames a second are shown (frame skip, below); with `RECOMP_FRAME_SKIP=0` flips land on a 60 Hz vblank grid at least 60/hz ticks apart and the game itself runs at the limit (a late frame waits for the next tick: 39 fps shows as 30) |
| `RECOMP_FRAME_SKIP=auto` \| `1` \| `0` | frame skip (toolkit): the game flips every 1/60 s -- the Tutorial charge needs that step -- and only some frames are shown; a frame not shown is not drawn. `auto` (`bin\fobos.exe` sets it on the GPU path when unset): shown at the cadence of `RECOMP_FPS_LIMIT` and only when the swapchain can take a frame without waiting, so an outside limit (Steam Deck, NVIDIA's Max Frame Rate, RTSS) drops frames instead of slowing the game; `1`: the cadence alone; `0`: off. 30 shows every other frame; 50, 45 and 40 alternate (45: 1-1-2) and judder a little. With `auto` the swapchain holds up to 2 frames (`RECOMP_GPU_RASTER_FRAME_LATENCY=1`-`3`): at 1 a heavy frame (6x5 + MSAA 2) missed the next flip in a window and was skipped with no limit at all |
| `fobos.ini` | beside `fobos.exe` or in the folder with `game\`: `NAME=VALUE` lines (`;` a comment) for the variables above, set only when the environment has not set them; `log=<file>` sends the game's messages there when nothing else catches them. The Steam Deck kit carries one (below); `bin\` has none |
| `RECOMP_VSH_THREADS=<n>` | threads for vertex programs (default: half the logical processors, at most 16; the Steam Deck kit's `fobos.ini` sets 6) |
| `RECOMP_XF_OFFCLIP=0` | a triangle batch wholly off the surface's clip rectangle is handed to the GPU back end after all (default: not sent when the back end's last call drew into the same colour surface and depth buffer) |
| `RECOMP_FRAME_SKIP_FORECAST=rate` | frame skip `auto`: the forecast of the next window always from the presenter's rate (default: only while the presenter or the GPU held a flip back within the last 64 flips) |
| `RECOMP_VSH_BATCH=0` | vertex programs one vertex at a time, as before the packets (default: four vertices at once on the helper threads and for small batches on the executor; not with one thread) |
| `RECOMP_VSH_BATCH_VERIFY=1` | diagnostics: every packet is rerun one vertex at a time and compared (`packet check: N vertices, 0 differ` in the `[GPU] vertex transform:` line) |
| `RECOMP_PB_SPLIT=0` | the `[GPU] executor:` line without its `split ms a flip` part (default: with it, ~0.06 ms a flip) |
| `RECOMP_GPU_RASTER_TAKEN_PAR=0` | the GPU path compares a big dirty target against guest RAM on one thread (default: its rows on the vertex helper threads) |
| `RECOMP_GPU_RASTER_INDEXED=0` | the GPU path gets every triangle corner in full, as before (default: each distinct vertex once and an index per corner) |
| `RECOMP_GPU_RASTER_INDEXED_VERIFY=1` | diagnostics: both forms are sent and every corner compared (`check N corners, D differ` in the `[GPURAST]` line) |
| `RECOMP_VSH_MIN_PARALLEL=<n>` | a batch with more than `n` unique vertices to run is shared out over those threads (default 64; `256` was the old cut-off) |
| `RECOMP_GPU_RASTER_EPOCH=method` | the GPU path ends its "guest memory unchanged" epoch at every pushbuffer method that drains the executor, as before; unset: only where the game can see the GPU's progress (the semaphore, NOP 5, reports, flips, the end of a kick) |
| `RECOMP_GPU_RASTER_EPOCH_VERIFY=1` | diagnostics: counts a texture or render target the CPU changed inside an epoch (`stale ...` in the `[GPURAST] epochs` line); 0 across the Tutorial, Ruby's bar and the route to the trader |
| `RECOMP_KEYBOARD=1` | keyboard as player 1 |
| `RECOMP_PAD_RECORD=<file>` | F8 records pad 1 into the file, F10 plays it back (time is kept in frames, so it needs `RECOMP_PB_EXEC`) |
| `RECOMP_PAD_SCRIPT="ms:button,..."` | scripted presses for headless runs, e.g. `25000:start,35000:a` |
| `RECOMP_RUMBLE=0` | the pad does not vibrate (default: the game's rumble reaches the pad through XInput; toolkit) |
| `RECOMP_PB_EXEC=1`, `RECOMP_FB_WINDOW=1` | execute the pushbuffer (draw) and show a window; both set by the launcher and `Play.cmd` |

Diagnostics: `RECOMP_FB_DUMP=prefix` writes frames as BMP, `RECOMP_WATCHDOG_SECS=N`
reports where the guest is after N seconds, `RECOMP_GPU_RASTER_PRESENT_DUMP=prefix`
dumps shown frames from the GPU path, `RECOMP_GPU_RASTER_PRESENT_HZ=<n>` acts out
an outside frame limit of n Hz for `RECOMP_FRAME_SKIP=auto`, and
`FBOS_PROFILE=<start>,<secs>` samples every thread (it prints `name @
module+0xRVA`; `py -3 tools/prof_resolve.py <fobos.log> --exe <fobos.exe>`
names the addresses on the PC from `fobos.pdb` and `fobos.map` beside the exe,
and prints a table of the busiest functions for every busy thread). stderr into
a file or a pipe is buffered (64 KB, flushed every 100 ms and before the game
ends); `FBOS_LOG_UNBUFFERED=1` writes it unbuffered as before (a console always
is). The GPU path
prints every 10 s `[GPU] executor: ... ms work a flip`, what the executor's CPU
thread costs. `RECOMP_GPU_RASTER_RC_STATS=1`
lists every register-combiner state with its draws and pixels (a state
missing from `config/gpu_rc_keys.txt` is also logged as `combiner state with
no shader of its own`: paste the line into the file and rebuild),
`RECOMP_GPU_RASTER_RC_GENERIC=1` draws every state with the general shader
(the own shaders match it bit for bit on WARP and within 1 in an 8-bit
channel on NVIDIA). `RECOMP_RASTER_THREADS=N` sets the CPU rasteriser's worker threads
(default: logical processors - 4), `RECOMP_FB_DUMP_FLIPS=<file>` dumps every flip
while the file exists (`1`: from the start), `RECOMP_KERNEL_LOG_BUDGET=N` logs
the first N kernel calls (200 by default), `RECOMP_USB_STATS=1` prints
controller transfer counts every 5 seconds, and `RECOMP_GPU_PROF=<secs>` prints
where the GPU's time per frame goes (toolkit);
`RECOMP_GPU_RASTER_PSCHECK=<ref.hlsl>[,<every>]` draws every `<every>`-th frame
again through a reference pixel shader and counts the pixels that differ
(toolkit, `deps/xboxrecomp/tests/nv2a_gpu_backend/ps_reference.hlsl`). `FBOS_TEST_LEVELUP=<secs>` raises player 1's "level gained" flag
that many seconds after a level loads, so the HUD shows "Press BACK to Level
Up" for its 4 seconds without playing to the next level (a test switch: no
points come with it).

## What this fork fixed

The toolkit fork's `gpu-rastr` branch, each change with a test in
`deps/xboxrecomp/tests`, plus the port itself.

**Rendering:** the Direct3D 11 back end; render targets sampled as textures
without readback; internal resolution, MSAA and SSAA; device loss falls back to the
CPU rasteriser.

**Graphics, on both paths:**
- particles (point sprites), which were missing altogether: steam, laser glow,
  radiation pools, smoke, shadows;
- red, oversaturated crates (0 × inf is 0 on NV2A);
- the radioactive pit's translucent green;
- character shadows on the GPU path (swizzled target);
- explosion decals (polygon offset);
- near-plane clipping;
- stale render targets overwriting reused memory;
- block artefacts in Bink video (a lifter bug in `movsx`);
- pushbuffer commands lost at the ring's wrap.

**Stability:**
- a hang loading the Tutorial (the executor owns the D3D fence);
- running out of memory after ten minutes (heap reclaim);
- likely, a freeze in the main menu with `intro.bik` looping: the game closes its archive
  handles twice (the freeze never reproduced, so the link is not proven).

**Speed:**
- vertex programs decoded once and run on several threads (66 → 130 fps by Ruby's bar);
- textures decoded about 18x faster, with DXT going straight to the GPU, which ended
  the hitches in Carbon's streets;
- no ten-second stutter from the runtime's report.

**Port:** the 16:9 patch, the Russian translation, the launcher, `Setup.cmd`, and
`boot_check`.

## Checks

| Check | Result | Command |
|---|---|---|
| Boot milestones, Interplay logo to Carbon, scripted pad | **9/9** on the CPU and the GPU path (the ninth: flips go on after Carbon loads) | `py -3 tools/boot_check.py` |
| Toolkit tests for this work (D3D11 on WARP, combiners, FFP, vertex programs, clipping, points, fence, kernel bridge, pad recording) | all pass | `deps/xboxrecomp/tests/<name>`: `cmake`, then `ctest` |
| Live play against a PS2 playthrough | Tutorial and Carbon match | by eye, frame by frame |

`boot_check` fails only on a regression against `config/boot_check_baseline.json`,
and prints SKIP on a machine without game data.

### Known issues

- Without `py -3 tools/russian.py apply` the disc's English text is not aligned
  to 4 bytes, and the names of Jesse and Richard in Carbon come out empty in
  the "Talk to" prompt.
- On the CPU rasteriser (`RECOMP_GPU_RASTER=0`, and the picture of a `compare`
  run) character shadows are not drawn; the GPU path draws them.
- Lines (`BEGIN_END` 2-4) are not drawn; nothing played so far uses them.
- On the CPU rasteriser (`RECOMP_GPU_RASTER=0`), triangles cut at the near
  plane can come out as a "camera wedge"
  ([picture](docs/images/known-camera-wedge.png)); the GPU path is not affected.
- After a GPU device loss, one frame shows the previous image.
- The main-menu freeze with `intro.bik` looping has not come back since the
  handle fixes, but it was never reproduced, so the cure is likely, not proven.
- In the Russian translation, dialogue windows have not yet been checked line by line in play.
- Frame skip at 50, 45 or 40 fps shows the 60 game frames unevenly (1-1-1-1-2,
  1-1-2, 1-2): a slight judder; 30 is even.
- On a Steam Deck (Proton Experimental, the kit's 1280x800, 1x, MSAA 2, the
  Performance frame limit off) the whole Tutorial (2026-11-19) and Carbon up
  to Jesse (2026-11-29) hold 60 (ROADMAP); a frame limit set in the
  Performance menu and the chapters after Carbon have not been run there yet.
  The kit crashed once
  (2026-11-18, on the first Bink movie); not again in the 15 Deck logs
  since, and the cause is not known.
- Where the shown picture changes surface (the chapter intro, Carbon's loading
  screen) frame skip can guess wrong once: a "stale read" in the log, and that
  one frame is filtered from the frame shown before instead of the one just
  skipped (1/60 s older; a dark loading screen).

## License

MIT, see [LICENSE](LICENSE). It covers the code in this repository only.
Fallout: Brotherhood of Steel and its data belong to their owners. PT Sans is
under the SIL Open Font License (`tools/ru/fonts/OFL.txt`).
