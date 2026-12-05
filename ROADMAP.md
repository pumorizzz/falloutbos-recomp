# Roadmap

## Done
- Power-on to gameplay with no arguments; Tutorial played through, Carbon
  played to the warehouse and back, graphics checked against a PS2
  playthrough frame by frame. Saves are written to `saves\UDATA\49500008`.
- GPU rasterisation (`RECOMP_GPU_RASTER`, toolkit `gpu-rastr`): Direct3D 11,
  presented from a swapchain, the default in `Play.cmd`. RTX 3080 Ti with the
  60 fps cap lifted: Carbon spawn about 146 fps, Ruby's bar about 130 (66
  before the vertex programs ran on several threads); the CPU rasteriser about
  17. What it fixed on the way is in the README, "What this fork fixed".
- The picture: 16:9 (Nemesis2000's patch mapped onto the USA image), 16:10 or
  4:3 picked at start from one exe, a 2560x1440 picture with borderless full
  screen, and an internal resolution with MSAA and SSAA (3x3 + 4x by default).
- Russian translation: dialogue, quests, menus and hints, item and character
  names, the XBE's own strings, Cyrillic in the game's three fonts, movie
  subtitles and the credits; English or Russian picked in the launcher.
- `bin\FalloutLauncher.exe`: aspect, resolution, SSAA, MSAA, picture size,
  full screen, frame-rate limit, language.
- Extras: the four movies on the disc the game never offers (Russian set).
- Loading a save works (a save converted from the PS2 version loaded, Vault
  Lab 4, 2026-11-14).
- GPU time per pixel (2026-11-17): the combiners' registers out of an indexed
  array, one pixel shader per path (screen, fixed-function, combiners by what
  their stages sample), compiled with the build; the picture bit for bit as
  before. By Ruby's bar at 6x5 + MSAA 2 the GPU's frame went from 24.6 to
  6.9 ms, and at that setting the game holds 60 fps (about 44-47 before).
- A pixel shader per combiner state (2026-11-18): the nine states the game
  uses (`config/gpu_rc_keys.txt`) each draw with a shader compiled for them,
  the rest with the general one. By the bar at 6x5 + MSAA 2 the span went
  6.5 -> 2.6-3.0 ms. On NVIDIA the main state differs by 1 in an 8-bit channel
  in tens of pixels a frame (accepted). Steam Deck: no state on the general
  shader, the GPU span 2.0-2.8 ms a frame.

## Next
- Not planned: drawing the scene's targets at
  their own width -- the HUD target writes depth into the buffer the scene
  then tests against, so they cannot have depth buffers of their own.
- Play past Carbon: later chapters have only been reached from a save, not played. Record the pass;
  compare with the PS2 playthrough where one covers the same place.
- Read the Russian dialogue windows line by line in play.
- Merge the toolkit's `gpu-rastr` with upstream xboxrecomp v0.16.0 (98 commits
  ahead; conflicts in 9 files: `src/kernel/` `kernel.h`, `kernel_bridge.c`,
  `kernel_hal.c`, `nv2a_pb_exec.c`, `xbox_memory_layout.c`, `src/usb/ohci.c`,
  `src/video/fb_present.c`, `tests/nv2a_vsh/nv2a_vsh_test.c`,
  `tools/recomp/lifter.py`, so a regen and a full re-check), then offer the
  fixes upstream and pin the toolkit version; then delete the `sub_000A4E60`
  override.
- Upstream the image-aliasing claim into xboxrecomp's contiguous allocator.

## Steam Deck and frame skip
- The kit on a Steam Deck OLED (`tools\package.ps1`, README-SteamDeck.txt;
  Proton Experimental, 1280x800, 1x, MSAA 2, the Performance limit off): the
  whole Tutorial holds 60 (2026-11-19: one 10 s window of 55 below 58 fps,
  the start-up one; the executor 9.0 ms a flip, ~15.8 before stage 5), and so
  do Carbon's camera pull-backs after a dialogue, the Matron to Jesse
  (2026-11-29: 25-27 ms of executor work a flip on 2026-11-19, now 12.7 ms at
  40 k vertex runs, the worst window 14.0 ms; no window below 58 flips from
  the executor). The steps are in the CHANGELOG, 2026-11-19 to 2026-11-29.
  Not run on a Deck yet: the Performance limit (90 Hz free, 90/45, 45/45,
  60/30, 40/40) and the Tutorial charge under it, the chapters after Carbon,
  and the fixes since that run (CHANGELOG, frame skip and the GPU present).
- The Deck's headroom is small: the worst window is 14.0 of 16.7 ms. A flip's
  12.9 ms there go to vertices 5.6, the back end 2.8 (`rt_taken` 1.6, 0.3 on
  the PC), triangles 2.0, other 2.2. If a later scene needs more: a faster
  `nv2a_vsh_run` (AVX2, 8 lanes, ~0.6-0.9 ms on the Deck), `rt_taken`,
  `fetch_attr` only for the inputs the program reads (~0.4 ms), no transform
  for a skipped frame (at the price of an exact replay).
- RTSS, and probably NVIDIA's Max Frame Rate, sleep inside Present: the
  waitable sees a free buffer, Present then blocks the executor, and the game
  slows as without frame skip. Measure with each; the fallback is a second
  device with a shared texture.

## Watch for
- Frame skip `auto` under an outside limiter (Steam Deck's, NVIDIA's, RTSS) with
  an uneven executor: while the presenter or the GPU holds a flip back within
  the last 64, the forecast follows the presenter's rate and credit, as before
  the Carbon fix, and can journal and replay windows (`replayed` = `mispredicted`
  in `[GPURAST] frame skip:`). Not changed on purpose (the Deck runs with the
  limit off in the kit); if a limited run shows it, that is the place.
- One crash on a Steam Deck, 2026-11-18 (the kit of then): `[FAULT]`, a write
  just past the guest's 64 MB (0x84000000) on the first Bink movie. Never seen
  on the PC, and no fault in the 15 Deck logs since (2026-11-19 to 2026-11-29);
  the cause is not known (late USB writes into the stack, suspected first, do
  not reach the word Bink counts with). If it comes back, keep `fobos.log` and
  the kit's exe.
- A stippled floor, and dotted floor tiles with black holes in Carbon: seen in
  early runs only, not in live play with the current build; cause unproven.
  If either comes back, dump the frame there and try the CPU path
  (`RECOMP_GPU_RASTER=0`) first.
- The main-menu freeze with `intro.bik` looping: two holes in the handle table
  are fixed (handles handed out in turn, `DUPLICATE_CLOSE_SOURCE`), but the
  freeze never reproduced, so the link is not proven. If it comes back, keep
  the process running and dissect it.

## Only if needed
- Vertex programs on the GPU (an HLSL interpreter of the NV2A program): only
  if a later level is slow; profile first, to see whether the title's thread,
  the executor or the GPU is the limit.
- On the CPU rasteriser, the executor waits for the vertex-program helpers by
  spinning; with more threads than cores that could cost a frame (not
  observed). Fallback to a sleep after a while, or fewer helpers there.
- Lines (`BEGIN_END` 2-4) are not drawn; nothing played so far uses them.
- The "camera wedge" (docs/images/known-camera-wedge.png): huge triangles
  after the near-plane clip that the CPU rasteriser computes in float; the
  GPU path is not affected.
- After a GPU device loss one frame shows the previous image.

## Required by REPO_RULES, not done yet
- `--headless --record out.mp4` (section 10): xboxrecomp has no ffmpeg pipe
  yet. Today: `RECOMP_FB_DUMP` frames, which work headless.

## Out of scope
- Distributing game data or generated C, in any form.
- The PS2 version.
