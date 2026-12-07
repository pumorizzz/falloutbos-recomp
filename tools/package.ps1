# The Steam Deck kit: a clean folder that runs by itself once fobos.exe is
# added to Steam as a non-Steam game (Proton) -- no variables; the launcher
# beside it is optional (it edits fobos.ini).
#
#   powershell -ExecutionPolicy Bypass -File tools\package.ps1 [-Out dist\fbos-deck]
#       [-Build build-dist] [-Scale 1|2] [-Lang ru|en] [-WithSaves] [-Pdb]
#       [-DryRun] [-Force]
#
# The folder:
#   fobos.exe            built with -DFBOS_STATIC_CRT=ON in its own build tree
#                        (-Build, default build-dist): the C runtime linked in,
#                        d3dcompiler_47 and Media Foundation loaded on first use
#   fobos.ini            tools\deck\fobos.ini (1280x800 16:10, GPU, MSAA 2x,
#                        frame skip auto, 6 vertex threads; -Scale sets the
#                        internal resolution)
#   FalloutLauncher.exe  tools\launcher, same build: beside fobos.exe it picks
#                        the settings into fobos.ini and starts the game
#   README-SteamDeck.txt tools\deck\README-SteamDeck.txt
#   game\                a copy of your game\ (the junction followed), in the
#                        language of -Lang: ru (the default) runs
#                        tools\russian.py apply on the COPY -- text, fonts, XBE
#                        strings and the movie subtitles; your game\ is never
#                        written. en puts the English text and XBE back in the
#                        copy where a Russian set is in place.
#                        With ru the exe built for the kit must carry
#                        FBOS-RU-CODE-FIXES n/n, all (10/10 now)
#                        (tools\russian.py code-mark): the code fixes
#                        come from your own game\default.xbe through
#                        regen.sh, never from the copy; the script stops
#                        otherwise. -DryRun checks
#                        what the next build would carry (gen\).
#   saves\               empty, or with -WithSaves your saves: only what the game
#                        reads back ($SaveDirs: UDATA\49500008 -- the saves and
#                        settings.dat -- and TDATA\49500008); not the HDD
#                        images Partition*.img (sparse here, 5 GB copied; the
#                        game makes them itself) nor pad recordings, nor a
#                        two-player save (fobos.hdr: the number of players,
#                        a dword at byte 28, is 2): the game will not load
#                        one with a single pad; the summary names it
#   fobos.pdb, fobos.map with -Pdb (for FBOS_PROFILE on the Deck: prof_resolve.py names by the map)
# Then the exe's imports, the folder's size and the exe's SHA-256.
#
# This is a personal copy of your own game data for your own device: nothing
# is uploaded, and dist\ is not in git (.gitignore). -DryRun checks and says
# what it would do, writing nothing.

param(
    [string]$Out = 'dist\fbos-deck',
    [string]$Build = 'build-dist',
    [ValidateSet(1, 2)][int]$Scale = 1,
    [ValidateSet('ru', 'en')][string]$Lang = 'ru',
    [switch]$WithSaves,
    [switch]$Pdb,
    [switch]$DryRun,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
function Abs($p) { if ([IO.Path]::IsPathRooted($p)) { $p } else { Join-Path $Root $p } }
$Out = Abs $Out
$Build = Abs $Build
$Game = Join-Path $Root 'game'
$Exe = Join-Path $Build 'dist-bin\fobos.exe'
$Launcher = Join-Path $Build 'dist-bin\FalloutLauncher.exe'
$Deck = Join-Path $PSScriptRoot 'deck'
# -WithSaves: the folders of saves\ the game reads a save back from, a whitelist.
# UDATA\<title id> holds the saves (one folder each: fobos.sav, fobos.hdr,
# SaveMeta.xbx), settings.dat and the title's images; TDATA\<title id> its title
# data. Everything else in saves\ is the runtime's own (Partition*.img, made at
# start) or development (pad recordings).
$SaveDirs = @('UDATA\49500008', 'TDATA\49500008')

function Say($m) { Write-Host $m }
function Fail($m) { Write-Host "package: $m" -ForegroundColor Red; exit 1 }

# ---- two-player saves (-WithSaves leaves them out) -----------------------------
# fobos.hdr holds the number of players as a dword at byte 28: 1, or 2 for a
# two-player game (the saves of 2026-11-14, the PS2 import). The game refuses
# to load a two-player save without a second pad, and the Deck has one.
function Test-CoopHeader([string]$Path) {
    $b = [IO.File]::ReadAllBytes($Path)
    return ($b.Length -ge 32 -and [BitConverter]::ToUInt32($b, 28) -eq 2)
}
function Get-CoopSaves([string]$Dir) {      # the two-player save folders under $Dir
    if (-not (Test-Path $Dir)) { return @() }
    return @(Get-ChildItem $Dir -Directory -Force | Where-Object {
        $h = Join-Path $_.FullName 'fobos.hdr'
        (Test-Path $h) -and (Test-CoopHeader $h)
    })
}
function Get-SaveName([string]$Dir) {        # SaveMeta.xbx's Name=, or ''
    $m = Join-Path $Dir 'SaveMeta.xbx'
    if (-not (Test-Path $m)) { return '' }
    $t = [Text.Encoding]::Unicode.GetString([IO.File]::ReadAllBytes($m)).TrimStart([char]0xFEFF)
    $r = [regex]::Match($t, '(?m)^Name=(.*?)\r?$')
    if ($r.Success) { return $r.Groups[1].Value }
    return ''
}

# ---- the exe's imports, read from the PE headers ---------------------------
function Get-PeImports([string]$Path) {
    $b = [IO.File]::ReadAllBytes($Path)
    $pe = [BitConverter]::ToInt32($b, 0x3C)
    $nsec = [BitConverter]::ToUInt16($b, $pe + 6)
    $optSize = [BitConverter]::ToUInt16($b, $pe + 20)
    $opt = $pe + 24
    $magic = [BitConverter]::ToUInt16($b, $opt)
    $dd = $opt + $(if ($magic -eq 0x20B) { 112 } else { 96 })
    $sec = $opt + $optSize
    $secs = for ($i = 0; $i -lt $nsec; $i++) {
        $s = $sec + 40 * $i
        [pscustomobject]@{ Va = [BitConverter]::ToUInt32($b, $s + 12)
                           Size = [Math]::Max([BitConverter]::ToUInt32($b, $s + 8),
                                              [BitConverter]::ToUInt32($b, $s + 16))
                           Raw = [BitConverter]::ToUInt32($b, $s + 20) }
    }
    function Off([uint32]$rva) {
        foreach ($s in $secs) {
            if ($rva -ge $s.Va -and $rva -lt $s.Va + $s.Size) { return [int]($rva - $s.Va + $s.Raw) }
        }
        return -1
    }
    function Name([uint32]$rva) {
        $o = Off $rva
        if ($o -lt 0) { return '?' }
        $e = $o
        while ($b[$e] -ne 0) { $e++ }
        [Text.Encoding]::ASCII.GetString($b, $o, $e - $o)
    }
    $normal = @(); $delay = @()
    $imp = [BitConverter]::ToUInt32($b, $dd + 8)          # IMAGE_DIRECTORY_ENTRY_IMPORT
    if ($imp) {
        $o = Off $imp
        while ($o -ge 0) {
            $nameRva = [BitConverter]::ToUInt32($b, $o + 12)
            if (-not $nameRva) { break }
            $normal += Name $nameRva
            $o += 20
        }
    }
    $dl = [BitConverter]::ToUInt32($b, $dd + 13 * 8)      # IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT
    if ($dl) {
        $o = Off $dl
        while ($o -ge 0) {
            $nameRva = [BitConverter]::ToUInt32($b, $o + 4)
            if (-not $nameRva) { break }
            $delay += Name $nameRva
            $o += 32
        }
    }
    [pscustomobject]@{ Normal = $normal; Delay = $delay }
}

function Show-Imports([string]$Path) {
    $i = Get-PeImports $Path
    Say ("  imports:       " + ($i.Normal -join ', '))
    Say ("  delay-loaded:  " + $(if ($i.Delay) { $i.Delay -join ', ' } else { '(none)' }))
    $crt = @($i.Normal | Where-Object { $_ -match '^(vcruntime|msvcp|api-ms-win-crt|ucrtbase)' })
    $eager = @($i.Normal | Where-Object { $_ -match '^(d3dcompiler|mfplat|mfreadwrite|mf\.dll)' })
    if ($crt) { Say "  WARNING: needs the C runtime installed: $($crt -join ', ')" }
    if ($eager) { Say "  WARNING: loaded at start, not on first use: $($eager -join ', ')" }
    return (-not $crt -and -not $eager)
}

# ---- the Russian code fixes in the exe -------------------------------------
# The code fixes of tools\russian.py (XBE_SITES; launcher.c k_code_va): without
# them the Russian strings come out cut to "...". The code that runs is the
# exe, built from the C generated from your own game\default.xbe, so the
# copy's russian.py apply below cannot add them. regen.sh marks the C with how
# many that XBE had out of how many there are (russian.py code-mark), and the
# launcher reads the same mark in bin\fobos.exe (exe_code_fixes). All of them
# are needed: n/m with n = m. Unlike the launcher, no mark is a stop too: the
# kit's exe is always built from the current gen\, and a gen\ without the mark
# predates code-mark. A real run checks the exe it built; -DryRun builds
# nothing, so it checks gen\, which the next build would carry.
$GenMark = Join-Path $Root 'src\game\recomp\gen\recomp_fbos_mark.c'
function Get-CodeFixes([string]$Path) {    # 'n/m' of the file's mark, or $null
    $text = [Text.Encoding]::GetEncoding(28591).GetString([IO.File]::ReadAllBytes($Path))
    $m = [regex]::Match($text, 'FBOS-RU-CODE-FIXES (\d+)/(\d+)')
    if ($m.Success) { return "$($m.Groups[1].Value)/$($m.Groups[2].Value)" }
    return $null
}
function Assert-CodeFixes([string]$Path, [string]$Source) {
    if ($Lang -ne 'ru') { return }
    $have = Get-CodeFixes $Path
    $m = if ($have) { [regex]::Match($have, '^(\d+)/(\d+)$') } else { $null }
    if ($m -and [int]$m.Groups[2].Value -gt 0 -and $m.Groups[1].Value -eq $m.Groups[2].Value) {
        Say "  code fixes:    $have (FBOS-RU-CODE-FIXES in $Source)"
        return
    }
    $why = if ($have) {
        "has only $have of the code fixes of tools\russian.py: it was built from a default.xbe without them"
    } else {
        "has no FBOS-RU-CODE-FIXES mark: it was built from a gen\ older than tools\russian.py code-mark"
    }
    Fail ("$Path ($Source) $why, and the Russian text would come out cut to `"...`".`n" +
          "  The kit's russian.py apply changes only the copy's data; the code comes " +
          "from your own game\default.xbe.`n" +
          "  Open Git Bash in $Root (right-click the folder, `"Open Git Bash here`") and run:`n" +
          "      py -3 tools/russian.py apply`n" +
          "      ./regen.sh --disasm`n" +
          "  then run tools\package.ps1 again (it builds the exe anew), or make an " +
          "English kit with -Lang en.")
}

# ---- checks ------------------------------------------------------------------
if (-not (Test-Path (Join-Path $Game 'default.xbe'))) { Fail "no $Game\default.xbe: unpack your disc first (Setup.cmd)" }
$full = [IO.Path]::GetFullPath($Out).TrimEnd('\') + '\'
foreach ($p in @($Game, (Join-Path $Root 'saves'), (Join-Path $Root 'bin'))) {
    $pf = [IO.Path]::GetFullPath($p).TrimEnd('\') + '\'
    if ($full.StartsWith($pf, [StringComparison]::OrdinalIgnoreCase)) { Fail "-Out must not be inside $p" }
}
$gameItem = Get-Item $Game -Force
$gameSrc = if ($gameItem.LinkType -eq 'Junction' -or $gameItem.LinkType -eq 'SymbolicLink') { @($gameItem.Target)[0] } else { $Game }
# Never anywhere the copy's russian.py apply could reach your own game\: not
# around game\ or its junction's target, not inside the target, and not where
# <Out>\game already leads somewhere else. -Force does not lift these.
function Under([string]$a, [string]$b) {      # $a is $b or inside it
    $fa = [IO.Path]::GetFullPath($a).TrimEnd('\') + '\'
    $fb = [IO.Path]::GetFullPath($b).TrimEnd('\') + '\'
    return $fa.StartsWith($fb, [StringComparison]::OrdinalIgnoreCase)
}
foreach ($g in @($Game, $gameSrc)) {
    if (Under $g $Out) { Fail "-Out $Out holds ${g}; pick a folder of its own (dist\fbos-deck)" }
    if (Under $Out $g) { Fail "-Out must not be inside ${g}" }
}
$outGame = Join-Path $Out 'game'
if (Test-Path $outGame) {
    $og = Get-Item $outGame -Force
    if ($og.LinkType) { Fail "$outGame is a $($og.LinkType) (to $(@($og.Target)[0])); the kit needs a real copy there" }
}
if ((Test-Path $Out) -and (Get-ChildItem $Out -Force | Select-Object -First 1) -and -not $Force) {
    Fail "$Out is not empty; remove it or pass -Force (files are replaced, nothing deleted)"
}
$bytes = (Get-ChildItem $gameSrc -Recurse -File -Force | Measure-Object Length -Sum).Sum
$py = Get-Command py -ErrorAction SilentlyContinue
if ($Lang -eq 'ru' -and -not $py) { Fail 'the Russian kit needs py -3 (tools\russian.py)' }
$coopDir = Join-Path (Join-Path $Root 'saves') $SaveDirs[0]
$coop = if ($WithSaves) { @(Get-CoopSaves $coopDir) } else { @() }

Say "package: the Steam Deck kit"
Say "  out:           $Out"
Say "  exe:           $Exe (build tree $Build, -DFBOS_STATIC_CRT=ON)"
Say ("  game:          $gameSrc, {0:N2} GB" -f ($bytes / 1GB))
Say "  language:      $Lang$(if ($Lang -eq 'ru') { ' (tools\russian.py apply on the copy: text, fonts, XBE strings, movie subtitles)' })"
Say "  scale:         ${Scale}x, MSAA 2x, 1280x800 16:10, frame skip auto, 6 vertex threads"
Say "  saves:         $(if ($WithSaves) { 'your saves: ' + (($SaveDirs | ForEach-Object { "saves\$_" }) -join ', ') } else { 'empty' })"
foreach ($c in $coop) {
    $n = Get-SaveName $c.FullName
    $label = if ($n) { " ($n)" } else { '' }
    Say "  left out:      saves\$($SaveDirs[0])\$($c.Name)$label -- a two-player save; the game will not load it with one pad"
}
Say "  pdb:           $(if ($Pdb) { 'yes (fobos.pdb, fobos.map)' } else { 'no' })"
Say "  A personal copy of your own game data for your own device; nothing is uploaded."

if ($DryRun) {
    $exeHave = $null
    if (Test-Path $Exe) {
        Say "  the kit's exe is built ($((Get-Item $Exe).LastWriteTime)):"
        [void](Show-Imports $Exe)
        $exeHave = Get-CodeFixes $Exe
    } else {
        Say "  the kit's exe is not built yet: it would be (cmake -DFBOS_STATIC_CRT=ON, a full build, 10-20 min)"
    }
    if ($Lang -eq 'ru') {
        # The next build carries what gen\ says, not what the last exe did.
        if (-not (Test-Path $GenMark)) {
            Say "  code fixes:    gen\ is not generated (no $GenMark); the build runs regen.sh, and the mark is checked after it"
        } else {
            $genHave = Get-CodeFixes $GenMark
            $exeShown = if ($exeHave) { $exeHave } else { 'no mark' }
            $genShown = if ($genHave) { $genHave } else { 'no mark' }
            if ((Test-Path $Exe) -and $exeShown -ne $genShown) {
                $exeWhat = if ($exeHave) { "its mark is $exeHave" } else { 'it has no mark' }
                Say "  the exe predates gen\: $exeWhat, the next build carries $genShown"
            }
            Assert-CodeFixes $GenMark 'gen\, what the next build carries'
        }
    }
    Say "package: dry run, nothing written"
    exit 0
}

# ---- the exe -------------------------------------------------------------------
if (-not (Test-Path (Join-Path $Build 'CMakeCache.txt'))) {
    Say "--> configure $Build"
    & cmake -S $Root -B $Build -A x64 "-DXBOXRECOMP_DIR=deps/xboxrecomp" -DFBOS_STATIC_CRT=ON
    if ($LASTEXITCODE) { Fail "cmake configure failed ($LASTEXITCODE)" }
}
Say "--> build fobos.exe and FalloutLauncher.exe in $Build"
& cmake --build $Build --config Release --target fbos FalloutLauncher --parallel
if ($LASTEXITCODE) { Fail "the build failed ($LASTEXITCODE)" }
if (-not (Test-Path $Exe)) { Fail "no $Exe after the build" }
if (-not (Test-Path $Launcher)) { Fail "no $Launcher after the build" }
Assert-CodeFixes $Exe 'the exe'

# ---- the folder --------------------------------------------------------------
New-Item -ItemType Directory -Force $Out | Out-Null
Copy-Item $Exe (Join-Path $Out 'fobos.exe') -Force
Copy-Item $Launcher (Join-Path $Out 'FalloutLauncher.exe') -Force
if ($Pdb) {
    Copy-Item (Join-Path $Build 'dist-bin\fobos.pdb') (Join-Path $Out 'fobos.pdb') -Force
    Copy-Item (Join-Path $Build 'dist-bin\fobos.map') (Join-Path $Out 'fobos.map') -Force
}
$ini = (Get-Content (Join-Path $Deck 'fobos.ini')) -replace '^RECOMP_GPU_RASTER_SCALE=.*$', "RECOMP_GPU_RASTER_SCALE=$Scale"
Set-Content (Join-Path $Out 'fobos.ini') $ini -Encoding ascii
Copy-Item (Join-Path $Deck 'README-SteamDeck.txt') (Join-Path $Out 'README-SteamDeck.txt') -Force

Say "--> copy game\ ($('{0:N2}' -f ($bytes / 1GB)) GB)"
# The junction's target as the source: robocopy copies what is in it; /XJ skips
# any junction further down.
& robocopy $gameSrc (Join-Path $Out 'game') /E /XJ /R:1 /W:1 /NFL /NDL /NP /NJH | Out-Host
if ($LASTEXITCODE -ge 8) { Fail "robocopy of game\ failed ($LASTEXITCODE)" }

$resx = Join-Path $Out 'game\resx'
if ($Lang -eq 'ru') {
    # An explicit ru: without it apply keeps the language the copy has in place.
    Say "--> Russian in the copy (tools\russian.py apply $resx ru)"
    & py -3 (Join-Path $Root 'tools\russian.py') apply $resx ru
    if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne 3) { Fail "russian.py apply failed ($LASTEXITCODE)" }
} else {
    # As the launcher's English (launcher.c set_language): the .en4 set (every
    # string on 4 bytes), or .en when there is no .en4, in place of the three
    # text files and of every level's own names, and of default.xbe only the bytes where its .en and .ru differ (the strings) --
    # the rest of the XBE stays as it is.
    foreach ($n in 'gtext.sdb', 'global.sdb', 'deftexte.sdb') {
        $en = Join-Path $resx "$n.en4"
        if (-not (Test-Path $en)) { $en = Join-Path $resx "$n.en" }
        if (Test-Path $en) { Copy-Item $en (Join-Path $resx $n) -Force }
    }
    foreach ($c in Get-ChildItem $resx -Directory -Filter 'c?') {
        foreach ($l in Get-ChildItem $c.FullName -Directory) {
            $sdb = Join-Path $l.FullName "$($l.Name).sdb"
            $src = "$sdb.en4"
            if (-not (Test-Path $src)) { $src = "$sdb.en" }
            if (Test-Path $src) { Copy-Item $src $sdb -Force }
        }
    }
    $xbe = Join-Path $Out 'game\default.xbe'
    if ((Test-Path "$xbe.en") -and (Test-Path "$xbe.ru")) {
        $cur = [IO.File]::ReadAllBytes($xbe)
        $en = [IO.File]::ReadAllBytes("$xbe.en")
        $ru = [IO.File]::ReadAllBytes("$xbe.ru")
        if ($cur.Length -ne $en.Length -or $en.Length -ne $ru.Length) {
            Fail "game\default.xbe is not the image its .en/.ru set was made from"
        }
        $changed = 0
        for ($i = 0; $i -lt $cur.Length; $i++) {
            if ($en[$i] -ne $ru[$i] -and $cur[$i] -ne $en[$i]) {
                if ($cur[$i] -ne $ru[$i]) { Fail "game\default.xbe's strings are neither the English nor the Russian ones" }
                $cur[$i] = $en[$i]; $changed++
            }
        }
        if ($changed) { [IO.File]::WriteAllBytes($xbe, $cur) }
        Say "  default.xbe: $changed bytes of the strings back to English"
    }
}
if ($py) {
    Say "--> the copy's language"
    & py -3 (Join-Path $Root 'tools\russian.py') status $resx
}

$saves = Join-Path $Out 'saves'
New-Item -ItemType Directory -Force $saves | Out-Null
if ($WithSaves) {
    foreach ($d in $SaveDirs) {
        $src = Join-Path (Join-Path $Root 'saves') $d
        if (-not (Test-Path $src)) { continue }
        $dst = Join-Path $saves $d
        Say "--> copy saves\$d"
        $rcArgs = @($src, $dst, '/E', '/XJ', '/R:1', '/W:1', '/NFL', '/NDL', '/NP', '/NJH')
        $skip = @()
        if ($d -eq $SaveDirs[0]) { $skip = @($coop | ForEach-Object { $_.FullName }) }
        if ($skip.Count) { $rcArgs += '/XD'; $rcArgs += $skip }
        & robocopy @rcArgs | Out-Host
        if ($LASTEXITCODE -ge 8) { Fail "robocopy of saves\$d failed ($LASTEXITCODE)" }
        foreach ($c in $coop) {
            $old = Join-Path $dst $c.Name
            if ($d -eq $SaveDirs[0] -and (Test-Path $old)) {
                Say "  WARNING: $old is there from an earlier kit (-Force deletes nothing); remove it by hand"
            }
        }
    }
}

# ---- what came out -----------------------------------------------------------
$kitExe = Join-Path $Out 'fobos.exe'
$total = (Get-ChildItem $Out -Recurse -File -Force | Measure-Object Length -Sum).Sum
Say ""
Say "package: $Out"
$clean = Show-Imports $kitExe
Say ("  size:          {0:N2} GB" -f ($total / 1GB))
Say "  fobos.exe SHA-256: $((Get-FileHash $kitExe -Algorithm SHA256).Hash)"
Say "  Next: copy the folder to the Deck (~/Games/fbos-deck/) and follow README-SteamDeck.txt."
Say "  It is a personal copy of your own game data: keep it to your own device."
if (-not $clean) { exit 2 }
exit 0
