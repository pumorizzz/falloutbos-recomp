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
  ahead; conflicts in `nv2a_pb_exec.c`, `tests/nv2a_vsh`, `tools/recomp/lifter.py`,
  so a regen and a full re-check), then offer the fixes upstream and pin the
  toolkit version; then delete the `sub_000A4E60` override.
- Upstream the image-aliasing claim into xboxrecomp's contiguous allocator.

## Steam Deck and frame skip
- Check the kit on a Steam Deck OLED (`tools\package.ps1`, README-SteamDeck.txt):
  the game at 60 under the Performance limit (90 Hz free, 90/45, 45/45, 60/30,
  40/40), the Tutorial charge at 45 and 30, the pad at once, `fobos.log`. Not run
  on a Deck yet: Proton, DXVK, gamescope's limiter, the APU's clocks and Steam
  Input are untested here.
- The Deck's CPU: the executor (~8 ms here, the transform on 8 threads) and the
  game (~8 ms) on a Zen 2 at 3.5 GHz with 4 cores may not fit 16.7 ms; then the
  game itself runs below 60 whatever frame skip does. Seen on the Deck
  (2026-11-19): heavy Tutorial scenes at 30-40 flips a second with the GPU at
  ~2.5 ms; the executor's thread does ~0.42 of the vertex transform (its share
  plus the 23 % not split across threads), then `memcmp`/`memset`/hashing.
  Stage 5 (2026-11-19) spread the small batches over the helper threads, made
  the back end's vertex conversion once per vertex, cleared the triangle record
  only for the software path, hashed in four chains and ended the epoch only
  where the game can see the GPU (`[GPU] executor:` reports the cost); on a PC
  imitating the Deck the bar's executor work went 9.4 -> 7.0-7.3 ms a flip;
  on the Deck the whole Tutorial holds 60 (one window of 55 below 58 fps, executor
  9.0 ms a flip, ~15.8 before). Carbon's camera pull-backs after a dialogue (the Matron
  with the Mayor, the raiders, Ruby, Jesse; up to 25-27 ms of executor work on
  the Deck, down to 17 fps): frame skip no longer journals when the executor
  itself is late, repeated vertices are read in place, batches off the clip
  rectangle are not sent to the GPU, the kit sets 6 vertex threads
  (2026-11-19, CHANGELOG); on the PC imitating the Deck the Matron's executor
  work went 16.5-17.1 -> 13.5-13.7 ms and 21-23 -> 31.5-31.8 flips in 0.5 s.
  Open: the run on a Deck is not done; if the pull-backs still sit below 60,
  the next candidates are indexed draws in the D3D11 back end (~1-1.5 ms: unique
  vertices and indices instead of a triangle list), a faster `nv2a_vsh_run`,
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
