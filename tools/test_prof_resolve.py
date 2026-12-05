"""Self-check of tools/prof_resolve.py. Run: py -3 tools/test_prof_resolve.py

FBOS_PROFILE lines end in module+RVA of the function, and prof_resolve.py names them on a PC
from fobos.pdb: the Steam Deck's profile (Wine) had `sub_*` unnamed and `common_getenv_nolock`
and `memcmp` only by luck of dbghelp. This builds a profile block from the RVAs of known
symbols of bin\\fobos.exe (SymFromName: sub_000DED51, recomp_unimpl, nv2a_pb_exec_method)
with the exe's own header line, and checks that

  - the names come back (and the guest address of a `sub_*`), a wait in ntdll is left out,
    a foreign module row stays as the host named it, a thread's start function is named;
  - the header of another build (another time stamp; another CodeView GUID) is exit 2, from
    the function and from the command line.

With bin\\fobos.map beside the exe (the names are checked against it) the static functions of
the toolkit, which the pdb's public symbols miss, come out by their own names (`vsh_worker`,
`xf_to_backend`, `hash_bytes`), also for an address inside the function (a fragment of it);
a map of another build is exit 2; no map is a warning and exit 0; a thread's table lists the
functions of the thread. The first block of checks runs with the pdb names only.

The lines are built from main.c's own formats (src/game/main.c, the [PROF] fprintf and snprintf
strings, turned into Python's), so a change there that prof_resolve's patterns do not follow
fails here -- first, in a block that needs no exe: the log made from those formats is parsed
and every field must come back.

SKIP (exit 0) without bin\\fobos.exe and bin\\fobos.pdb (the map cases: without the map; the
format block runs anyway). Windows only (dbghelp). Prints
`prof_resolve: OK|N FAILED`.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import prof_resolve as pr  # noqa: E402

EXE = os.path.join(ROOT, "bin", "fobos.exe")
MAIN_C = os.path.join(ROOT, "src", "game", "main.c")
failures = 0
F = {}          # kind -> the Python format made from main.c's C one

BODY = r'(?:[^"\\]|\\.)*'
STR = '(' + BODY + ')'


def check(ok, what):
    global failures
    if not ok:
        print("FAIL: " + what)
        failures += 1


def c_to_py(fmt):
    """A C format of main.c as a Python one: no \\n, no length modifiers, unsigned as signed."""
    fmt = fmt.replace("\\n", "")

    def sub(m):
        if m.group(0) == "%%":
            return "%%"
        return "%" + m.group(1) + ("d" if m.group(2) in "uU" else m.group(2))
    return re.sub(r"%%|%([-+ #0]*\d*(?:\.\d+)?)(?:ll|l|h|z)?([a-zA-Z])", sub, fmt)


def load_formats():
    """main.c's [PROF] formats into F; False (after a FAIL) if one is missing or not unique."""
    try:
        with open(MAIN_C, encoding="utf-8", errors="replace") as f:
            src = f.read()
    except OSError as e:
        check(False, "src/game/main.c is readable (%s)" % e)
        return False
    prof = re.findall(r'"(\[PROF\] ' + BODY + ')"', src)
    found = {k: [] for k in ("image", "thread", "sampling", "total", "row")}
    for s in prof:
        if s.startswith("[PROF] image "):
            found["image"].append(s)
        elif s.startswith("[PROF] thread "):
            found["thread"].append(s)
        elif s.startswith("[PROF] sampling"):
            found["sampling"].append(s)
        elif "samples, top functions" in s:
            found["total"].append(s)
        elif s.startswith("[PROF] %5.1f%%"):
            found["row"].append(s)
        # "threads past ..." is not parsed by prof_resolve
    found["name"] = re.findall(r'snprintf\(name,\s*sizeof name,\s*"' + STR + r'"', src)
    found["name"] = [s for s in found["name"] if "@" in s]
    found["key"] = re.findall(r'snprintf\(key,\s*sizeof\(key\),\s*"' + STR + r'"', src)
    found["start"] = re.findall(r'snprintf\(out,\s*n,\s*"' + STR + r'"', src)
    found["start"] = [s for s in found["start"] if "+0x" in s]
    ok = True
    for kind, lst in found.items():
        if len(lst) != 1:
            check(False, "the [PROF] %s format is not in src/game/main.c exactly once (found %d)"
                  % (kind, len(lst)))
            ok = False
        else:
            F[kind] = c_to_py(lst[0])
    return ok


# The profile's lines, as main.c writes them.
def img_line(name, base, size, stamp, pdb):
    return F["image"] % (name, base, size, stamp, pdb)


def sampling_line(secs):
    return F["sampling"] % secs


def total_line(n):
    return F["total"] % n


def modrva(mod, rva):
    return F["start"] % (mod, rva)


def row_line(pct, n, tid, head, mod, approx, rva):
    name = F["name"] % (head, mod, "~" if approx else "", rva)
    return F["row"] % (pct, n, F["key"] % (tid, name))


def thread_line(tid, n, busy, pct, start):
    return F["thread"] % (tid, n, busy, pct, start)


def format_cases():
    """The log made from main.c's formats comes back through prof_resolve.parse field for field."""
    pdb = "{0123ABCD-4567-89AB-CDEF-0123456789AB}-1"
    il = img_line("fobos.exe", 0x140000000, 0x2A0000, 0x65F1A2B3, pdb)
    rl = [row_line(30.0, 300, 100, "<host name>", "fobos.exe", False, 0x1A2B30),
          row_line(5.0, 50, 200, "ntdll.dll!NtWaitForSingleObject+0x14", "ntdll.dll", False, 0x9D4C0),
          row_line(3.0, 30, 102, "??", "fobos.exe", True, 0x4F00)]
    tl = [thread_line(100, 300, 280, 93.0, modrva("fobos.exe", 0x1A2B30)),
          thread_line(300, 20, 5, 25.0, "?")]
    text = "\n".join([sampling_line(20), il, total_line(1000)] + rl + tl) + "\n"
    img, rows, threads, total = pr.parse(text)
    check(img == dict(name="fobos.exe", base=0x140000000, size=0x2A0000, time=0x65F1A2B3, pdb=pdb),
          "the [PROF] image format (%r) is parsed by prof_resolve (got %r)" % (il, img))
    check(total == 1000, "the [PROF] total format (%r) is parsed (got %r)" % (total_line(1000), total))
    check(len(rows) == 3, "the [PROF] row format is parsed: %d of 3 rows (%r)" % (len(rows), rl[0]))
    if len(rows) == 3:
        for line, row, want in zip(rl, rows, [
                dict(n=300, tid=100, mod="fobos.exe", approx=False, rva=0x1A2B30),
                dict(n=50, tid=200, mod="ntdll.dll", approx=False, rva=0x9D4C0),
                dict(n=30, tid=102, mod="fobos.exe", approx=True, rva=0x4F00)]):
            got = dict((k, row[k]) for k in want)
            check(got == want, "the [PROF] row %r is parsed as %r, want %r" % (line, got, want))
    check(len(threads) == 2, "the [PROF] thread format is parsed: %d of 2 threads (%r)"
          % (len(threads), tl[0]))
    if len(threads) == 2:
        check(threads[0] == dict(tid=100, n=300, busy=280, mod="fobos.exe", rva=0x1A2B30),
              "the [PROF] thread line %r is parsed as %r" % (tl[0], threads[0]))
        check(threads[1] == dict(tid=300, n=20, busy=5, mod=None, rva=0),
              "the [PROF] thread line with `start ?` (%r) is parsed as %r" % (tl[1], threads[1]))


def map_cases(image, stamp, pdb):
    """The names from fobos.map: statics, fragments, another build's map, no map."""
    mp = EXE[:-4] + ".map"
    if not os.path.isfile(mp):
        print("prof_resolve: SKIP the map cases (no bin\\fobos.map)")
        return
    lm = pr.LinkMap(mp)
    check(lm.stamp == stamp, "bin\\fobos.map is of bin\\fobos.exe (map 0x%X, exe 0x%X)" % (lm.stamp, stamp))
    by_name = {v[0]: r for r, v in lm.syms.items()}
    # static functions of the toolkit that the pdb's public symbols miss; a function the compiler
    # inlines is no symbol (backend_from_xf is now inside its callers), so these are the ones that
    # stay out of line -- rename one here when a build drops it from the map
    statics = ["vsh_worker", "xf_to_backend", "hash_bytes"]
    rvas = []
    for n in statics:
        r = by_name.get(n)
        check(r is not None, "the map has %s" % n)
        rvas.append(r or 0)

    def block(rows, thread100=None):
        lines = [sampling_line(20), image, total_line(1000)]
        for n, tid, r in rows:
            lines.append(row_line(n / 10.0, n, tid, "<host name>", "fobos.exe", False, r))
        lines.append(thread100 or thread_line(100, 300, 280, 93.0, modrva("fobos.exe", rvas[0])))
        return "\n".join(lines) + "\n"

    # (a) the statics by their own names, not the nearest public symbol the pdb has
    code, text = pr.resolve(block([(300, 100, rvas[0]), (200, 100, rvas[1]), (100, 100, rvas[2])]), EXE)
    check(code == 0, "(a) a log of this build with the map resolves (exit %d: %s)" % (code, text[:200]))
    for n in statics:
        check(n in text, "(a) %s named" % n)
    check("nv2a_pb_set_wake" not in text and "xbox_XcVerifyPKCS1Signature" not in text,
          "(a) no neighbouring public name stands in for a static")
    check("xf_to_backend [nv2a_pb_exec]" in text, "(a) the object file is shown")

    # (b) an address inside the function (a fragment) is the same row
    nxt = lm.rvas[lm.rvas.index(rvas[1]) + 1] if rvas[1] in lm.rvas else rvas[1] + 0x100
    off = min(0x40, (nxt - rvas[1]) // 2)
    code, text = pr.resolve(block([(300, 100, rvas[1]), (200, 100, rvas[1] + off)]), EXE)
    check(code == 0 and text.count("xf_to_backend [nv2a_pb_exec]") >= 1
          and "  50.0%      500  xf_to_backend" in text,
          "(b) a fragment inside xf_to_backend (+0x%X) joins its row (exit %d)" % (off, code))

    with tempfile.TemporaryDirectory() as td:
        # (c) a map of another build, by --map
        bad_map = os.path.join(td, "other.map")
        with open(mp, encoding="latin-1") as f, open(bad_map, "w", encoding="latin-1") as g:
            for line in f:
                if "Timestamp is" in line:
                    line = line.replace("%x" % stamp, "%x" % (stamp ^ 0x10), 1)
                g.write(line)
        log = os.path.join(td, "x.log")
        with open(log, "w") as f:
            f.write(block([(300, 100, rvas[0])]))
        script = os.path.join(ROOT, "tools", "prof_resolve.py")
        r = subprocess.run([sys.executable, "-I", script, log, "--exe", EXE, "--map", bad_map],
                           capture_output=True, text=True)
        check(r.returncode == 2 and "the map is from another build" in r.stdout,
              "(c) a map of another build is exit 2 (got %d: %s)" % (r.returncode, r.stdout[:120]))
        # the same log, the right map beside the exe: exit 0
        r = subprocess.run([sys.executable, "-I", script, log, "--exe", EXE], capture_output=True, text=True)
        check(r.returncode == 0 and "vsh_worker" in r.stdout, "the command line, the map beside the exe")

        # (d) exe and pdb without a map: the pdb's names and a warning, exit 0
        sub = os.path.join(td, "nomap")
        os.mkdir(sub)
        exe2 = os.path.join(sub, "fobos.exe")
        shutil.copy(EXE, exe2)
        shutil.copy(EXE[:-4] + ".pdb", os.path.join(sub, "fobos.pdb"))
        code, text = pr.resolve(block([(300, 100, rvas[0])]), exe2)
        check(code == 0 and "no fobos.map beside the exe" in text,
              "(d) no map: a warning and exit 0 (got %d)" % code)

    # (e) the thread's own table names the static
    code, text = pr.resolve(block([(300, 100, rvas[0]), (50, 101, rvas[2])]), EXE)
    tbl = text[text.find("tid   100"):]
    check(code == 0 and "vsh_worker" in tbl.split("\n")[1], "(e) the table of thread 100 holds vsh_worker")


def main():
    if not load_formats():
        print("prof_resolve: %d FAILED" % failures)
        return 1
    format_cases()
    if failures:
        print("prof_resolve: %d FAILED" % failures)
        return 1
    if os.name != "nt" or not os.path.isfile(EXE) or not os.path.isfile(EXE[:-4] + ".pdb"):
        print("prof_resolve: SKIP the exe cases (no bin\\fobos.exe and fobos.pdb); the formats of main.c are OK")
        return 0
    stamp, size, pdb = pr.pe_info(EXE)
    sym = pr.Pdb(EXE)
    names = ["sub_000DED51", "recomp_unimpl", "nv2a_pb_exec_method"]
    rvas = [sym.rva_of(n) for n in names]
    check(all(r is not None for r in rvas), "the pdb has %s" % names)
    if failures:
        return 1
    image = img_line("fobos.exe", 0x140000000, size, stamp, pdb)

    def block(image_line, extra=()):
        lines = [sampling_line(20), image_line, total_line(1000)]
        # the pdb's own symbol start + a few bytes: the profiler writes the function's start
        for k, (n, r) in enumerate(zip((300, 200, 100), rvas)):
            lines.append(row_line(n / 10.0, n, 100 + k, "<host name>", "fobos.exe", False, r))
        lines.append(row_line(5.0, 50, 200, "ntdll.dll!NtWaitForSingleObject+0x14", "ntdll.dll", False, 0x9D4C0))
        lines.append(row_line(4.0, 40, 201, "<d3d11.dll>", "d3d11.dll", False, 0x1234))
        lines.append(row_line(3.0, 30, 102, "??", "fobos.exe", True, rvas[0] + 0x10))
        lines.extend(extra)
        lines.append(thread_line(100, 300, 280, 93.0, modrva("fobos.exe", rvas[2])))
        lines.append(thread_line(200, 50, 0, 0.0, modrva("ntdll.dll", 0x2000)))
        lines.append(thread_line(300, 20, 5, 25.0, "?"))
        return "\n".join(lines) + "\n"

    code, text = pr.resolve(block(image), EXE, map_path="")      # the pdb's names only
    check(code == 0, "a log of this build resolves (exit %d: %s)" % (code, text[:200]))
    for n in names:
        check(n in text, "%s named" % n)
    check("(guest 0x000DED51)" in text, "the guest address of sub_000DED51")
    check("NtWaitForSingleObject" not in text, "the wait is left out")
    check("<d3d11.dll> @ d3d11.dll+0x1234" in text, "a foreign module row stays as the host named it")
    check("no unwind entry" in text, "a ~ row is marked")
    check("start nv2a_pb_exec_method" in text, "a thread's start function is named")
    check("tid   300" in text and "start ? (the thread had ended)" in text,
          "a thread with `start ?` is kept")
    # one function of a foreign module is one row, whatever the sample's offset in it
    dup = row_line(2.0, 20, 202, "ntdll.dll!NtDoSomething", "ntdll.dll", False, 0x5000)
    code, text = pr.resolve(block(image, extra=(dup, dup)), EXE, map_path="")
    check(text.count("ntdll.dll!NtDoSomething @ ntdll.dll+0x5000") == 1
          and "  4.0%       40  ntdll.dll!NtDoSomething" in text,
          "the samples of one foreign function are one row")

    # another build: the time stamp, then the CodeView GUID
    code, text = pr.resolve(block(image.replace("time 0x%X" % stamp, "time 0x%X" % (stamp ^ 0x10))), EXE,
                            map_path="")
    check(code == 2 and "another build" in text, "another time stamp is exit 2 (got %d)" % code)
    guid = pdb[1:9]
    other = pdb.replace(guid, "%08X" % (int(guid, 16) ^ 1), 1)
    code, text = pr.resolve(block(image.replace(pdb, other)), EXE, map_path="")
    check(code == 2 and "CodeView" in text, "another CodeView GUID is exit 2 (got %d)" % code)

    with tempfile.TemporaryDirectory() as td:
        good, bad = os.path.join(td, "good.log"), os.path.join(td, "bad.log")
        with open(good, "w") as f:
            f.write(block(image))
        with open(bad, "w") as f:
            f.write(block(image.replace(pdb, other)))
        script = os.path.join(ROOT, "tools", "prof_resolve.py")
        r = subprocess.run([sys.executable, "-I", script, good, "--exe", EXE, "--map", ""],
                           capture_output=True, text=True)
        check(r.returncode == 0 and "recomp_unimpl" in r.stdout, "the command line, a log of this build")
        r = subprocess.run([sys.executable, "-I", script, bad, "--exe", EXE], capture_output=True, text=True)
        check(r.returncode == 2, "the command line, another build: exit 2 (got %d)" % r.returncode)

    map_cases(image, stamp, pdb)
    print("prof_resolve: %s" % ("OK" if not failures else "%d FAILED" % failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
