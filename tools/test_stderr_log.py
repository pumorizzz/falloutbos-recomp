#!/usr/bin/env python3
"""Self-check of fobos.exe's stderr buffering (src/game/main.c,
fbos_stderr_buffering / fbos_log_check).

Run: py -3 tools/test_stderr_log.py [path\\to\\fobos.exe]   (default bin\\fobos.exe;
from the port root; pytest is not installed)

Background: unbuffered, the UCRT formats each fprintf into a file or a pipe a
character at a time -- a WriteFile per byte -- and PowerShell's Start-Process
-RedirectStandardError hands the game a write-through handle, so every byte
reached the disk (the stalls of the Carbon camera runs). stderr into a file or
a pipe is therefore fully buffered (64 KB) with a flush every 100 ms; a console
and FBOS_LOG_UNBUFFERED=1 keep it unbuffered. What can go wrong silently: the
buffer never flushed (a live log stays empty), the tail lost at the end of the
process (HAL exit, an access violation), the console case buffered, the
write-through cost back.

Runs the exe in an empty directory with FBOS_LOG_CHECK=<mode>, which acts right
after the exception handler is installed, before anything loads. No exe: SKIP.
"""
import ctypes
import msvcrt
import os
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

failures = 0


def check(ok, what, detail=''):
    global failures
    if not ok:
        failures += 1
    print(f'  {"PASS" if ok else "FAIL"}  {what}' + (f'  ({detail})' if detail and not ok else ''))


def make_env(mode, extra=None):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith('RECOMP_') and not k.startswith('FBOS_')}
    env['FBOS_LOG_CHECK'] = mode
    env.update(extra or {})
    return env


def read(path):
    with open(path, 'rb') as f:
        return f.read().decode('utf-8', 'replace')


def buffered_flag(stdout_text):
    for line in stdout_text.splitlines():
        if line.startswith('log-check buffered='):
            return line.split('=', 1)[1].strip()
    return None


def mode_to(exe, cwd, tmp, name, stderr_kind, extra=None):
    """FBOS_LOG_CHECK=mode with stderr in a file or a pipe; the flag it prints."""
    env = make_env('mode', extra)
    if stderr_kind == 'file':
        with open(os.path.join(tmp, name), 'wb') as f:
            p = subprocess.run([exe], cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=f, timeout=60)
    else:
        p = subprocess.run([exe], cwd=cwd, env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=60)
    return p.returncode, buffered_flag(p.stdout.decode('utf-8', 'replace'))


def mode_console(exe, cwd, tmp):
    """stderr = the console of a new window: an inner Python started with
    CREATE_NEW_CONSOLE and no redirections runs the exe with only stdout caught."""
    out = os.path.join(tmp, 'console.out')
    inner = ('import subprocess, sys; f = open(sys.argv[2], "wb"); '
             'sys.exit(subprocess.run([sys.argv[1]], stdout=f).returncode)')
    p = subprocess.Popen([sys.executable, '-I', '-c', inner, exe, out], cwd=cwd,
                         env=make_env('mode'), creationflags=subprocess.CREATE_NEW_CONSOLE)
    p.wait(timeout=60)
    return p.returncode, buffered_flag(read(out))


def write_through_file(path):
    """A file handle opened FILE_FLAG_WRITE_THROUGH, inheritable, as an fd:
    what Start-Process -RedirectStandardError gives the child."""
    class SA(ctypes.Structure):
        _fields_ = [('n', wintypes.DWORD), ('d', wintypes.LPVOID), ('i', wintypes.BOOL)]
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateFileW.restype = wintypes.HANDLE
    k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                              wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    sa = SA(ctypes.sizeof(SA), None, True)
    h = k.CreateFileW(path, 0x40000000, 1, ctypes.byref(sa), 2, 0x80000000 | 0x80, None)
    if h in (None, wintypes.HANDLE(-1).value):
        raise OSError(ctypes.get_last_error(), 'CreateFileW')
    return msvcrt.open_osfhandle(h, 0)


def burst_seconds(exe, cwd, path, extra=None):
    fd = write_through_file(path)
    try:
        t0 = time.perf_counter()
        p = subprocess.run([exe], cwd=cwd, env=make_env('burst', extra),
                           stdout=subprocess.DEVNULL, stderr=fd, timeout=300)
        dt = time.perf_counter() - t0
    finally:
        os.close(fd)
    return p.returncode, dt


def main(argv):
    exe = argv[1] if len(argv) > 1 else os.path.join(ROOT, 'bin', 'fobos.exe')
    if not os.path.isfile(exe):
        print(f'stderr_log: SKIP (no {exe}; build first)')
        return 0
    exe = os.path.abspath(exe)
    tmp = tempfile.mkdtemp(prefix='fobos_log_')
    cwd = os.path.join(tmp, 'empty')
    os.makedirs(cwd)
    try:
        print('A. which stderr is buffered')
        rc, b = mode_to(exe, cwd, tmp, 'a_file.log', 'file')
        check(rc == 0 and b == '1', 'a file: buffered', f'rc={rc} buffered={b}')
        rc, b = mode_to(exe, cwd, tmp, '', 'pipe')
        check(rc == 0 and b == '1', 'a pipe: buffered', f'rc={rc} buffered={b}')
        rc, b = mode_to(exe, cwd, tmp, 'a_unb.log', 'file', {'FBOS_LOG_UNBUFFERED': '1'})
        check(rc == 0 and b == '0', 'FBOS_LOG_UNBUFFERED=1: unbuffered', f'rc={rc} buffered={b}')
        rc, b = mode_console(exe, cwd, tmp)
        check(rc == 0 and b == '0', 'a console: unbuffered', f'rc={rc} buffered={b}')
        text = read(os.path.join(tmp, 'a_file.log'))
        check('[LOG] stderr buffered' in text, 'the log says so', repr(text[:80]))

        print('B. a live log')
        live = os.path.join(tmp, 'live.log')
        with open(live, 'wb') as f:
            p = subprocess.Popen([exe], cwd=cwd, env=make_env('live'), stdout=subprocess.DEVNULL,
                                 stderr=f)
            try:
                t0 = time.perf_counter()
                seen = None
                while time.perf_counter() - t0 < 5:
                    if 'log-check live marker' in read(live):
                        seen = time.perf_counter() - t0
                        break
                    time.sleep(0.05)
            finally:
                p.kill()        # this process only, by its handle
                p.wait()
        check(seen is not None and seen <= 1.0,
              'the marker is in the file within 1 s, with no flush of its own',
              f'{seen}')

        print('C. the tail at the end of the process')
        ex = os.path.join(tmp, 'exit.log')
        with open(ex, 'wb') as f:
            p = subprocess.run([exe], cwd=cwd, env=make_env('exit'), stdout=subprocess.DEVNULL,
                               stderr=f, timeout=60)
        text = read(ex)
        check('log-check exit marker' in text and '[EXIT] HalReturnToFirmware' in text,
              'HalReturnToFirmware: marker and [EXIT] line', repr(text[-120:]))
        bc = os.path.join(tmp, 'bugcheck.log')
        with open(bc, 'wb') as f:
            p = subprocess.run([exe], cwd=cwd, env=make_env('bugcheck'), stdout=subprocess.DEVNULL,
                               stderr=f, timeout=60)
        text = read(bc)
        check('log-check bugcheck marker' in text and '[EXIT] KeBugCheck 0x00001234' in text,
              'KeBugCheck: marker and [EXIT] line', repr(text[-120:]))
        check(p.returncode == 0x1234, 'KeBugCheck exits with the bugcheck code', f'rc={p.returncode}')
        sd = os.path.join(tmp, 'shutdown.log')
        with open(sd, 'wb') as f:
            p = subprocess.run([exe], cwd=cwd, env=make_env('shutdown'), stdout=subprocess.DEVNULL,
                               stderr=f, timeout=60)
        text = read(sd)
        check('log-check shutdown marker' in text and '[EXIT] HalInitiateShutdown' in text,
              'HalInitiateShutdown: marker and [EXIT] line', repr(text[-120:]))
        check(p.returncode == 0, 'HalInitiateShutdown exits with 0', f'rc={p.returncode}')
        fl = os.path.join(tmp, 'fault.log')
        with open(fl, 'wb') as f:
            p = subprocess.run([exe], cwd=cwd, env=make_env('fault'), stdout=subprocess.DEVNULL,
                               stderr=f, timeout=60)
        text = read(fl)
        check('log-check fault marker' in text and '[FAULT] access violation' in text,
              'an access violation: marker and [FAULT] line', repr(text[-120:]))
        check(p.returncode != 0, 'the process ends with an error', f'rc={p.returncode}')

        print('D. a write-through handle (Start-Process -RedirectStandardError)')
        rc1, t_buf = burst_seconds(exe, cwd, os.path.join(tmp, 'wt_buf.log'))
        rc2, t_unb = burst_seconds(exe, cwd, os.path.join(tmp, 'wt_unb.log'),
                                   {'FBOS_LOG_UNBUFFERED': '1'})
        n_buf = read(os.path.join(tmp, 'wt_buf.log')).count('log-check burst line')
        n_unb = read(os.path.join(tmp, 'wt_unb.log')).count('log-check burst line')
        check(rc1 == 0 and rc2 == 0 and n_buf == 2000 and n_unb == 2000,
              'the 2000 lines all arrive, both ways', f'{rc1} {rc2} {n_buf} {n_unb}')
        ratio = t_unb / t_buf if t_buf > 0 else 0
        check(ratio >= 5, 'buffered burst is 5x faster than unbuffered',
              f'buffered {t_buf:.2f} s, unbuffered {t_unb:.2f} s, x{ratio:.1f}')
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

    print('stderr_log: OK' if not failures else f'stderr_log: {failures} FAILED')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
