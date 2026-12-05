#!/usr/bin/env python3
"""Self-check of tools/russian.py (the Russian translation of Fallout: BoS).

Run: py -3 tools/test_russian.py   (from the port root; pytest is not installed)

Background: `apply` used to read the translation files only after it had
written the fonts and the XBE, so a bad line left the game half translated,
and the error did not say which file. A line with no TAB blanked its string
silently; a movie cue past what the port keeps (recomp_manual.c: 48 a movie,
191 bytes, 4 lines) was dropped unsaid. And on a copy of the XBE: a Russian an
earlier apply wrote must still count as this tool's own after the credits'
text changed, and `revert` must not delete the English backup it could not
restore from.

A, B and C need no data, D no data either (a temporary tree), E a copy of
game/default.xbe.en or game/default.xbe (missing: SKIP). F (.sdb.en4, the
language in place, revert) needs no data, G reads the .sdb.en of game/ (without
them SKIP). Nothing here writes into game\\.

H (the translation's invariants) reads only tools/ru; H5 compares
tools/ru/gtext-en-tokens.tsv with game/resx/gtext.sdb.en (without it SKIP). H6: the
60 level names (gtext keyed by the game's wide hash 0x14BE0 of the level id) are
translated, at most 28 characters, and the strings whose text is a level id stay
English. I
(sdb_insert's probing), J (the fonts in sfx.clp) and K (an .sdb in Russian
without .en) need no data: synthetic files in a temporary directory.
`py -3 tools/test_russian.py --write-en-tokens` writes
tools/ru/gtext-en-tokens.tsv from game/resx/gtext.sdb.en (read only) and exits.
"""
import collections
import io
import os
import re
import shutil
import struct
import sys
import tempfile
import zlib

sys.stdout.reconfigure(errors='backslashreplace')   # U+0080..U+008F in the details, on a cp1251 console

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import russian  # noqa: E402

failures = 0


def check(ok, what, detail=''):
    global failures
    if not ok:
        failures += 1
    print(f'  {"PASS" if ok else "FAIL"}  {what}' + (f'  ({detail})' if detail and not ok else ''))


def write(path, text):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)


def raises(fn, *needles):
    """The ValueError's message if fn raises one with all the needles in it."""
    try:
        fn()
    except ValueError as e:
        return str(e) if all(n in str(e) for n in needles) else None
    return None


FMT = re.compile(r'%[-+0-9.]*[a-zA-Z%]')
ICON_ART = ('\x85', '\x8f')     # an ellipsis or a quote in prose more often than an icon (scratch/ru/check.py)
EN_TOKENS = os.path.join(ROOT, 'tools', 'ru', 'gtext-en-tokens.tsv')


def tokens(s):
    """The % specifiers and the button icons ({ | } ~, U+0080..U+008F) of s, in order."""
    out, i = [], 0
    while i < len(s):
        m = FMT.match(s, i)
        if m:
            out.append(m.group())
            i = m.end()
            continue
        if s[i] in '{|}~' or 0x80 <= ord(s[i]) <= 0x8F:
            out.append(s[i])
        i += 1
    return out


def tok_str(t):
    return ' '.join('\\u%04x' % ord(x) if len(x) == 1 and 0x80 <= ord(x) <= 0x8F else x for x in t)


def en_tokens_from_game():
    p = os.path.join(ROOT, 'game', 'resx', 'gtext.sdb.en')
    if not os.path.isfile(p):
        return None
    ents, _ = russian.sdb_read(russian.read_file(p))
    return {h: tokens(s) for _, h, s in ents if tokens(s)}


def en_tokens_file():
    out = {}
    with open(EN_TOKENS, encoding='utf-8') as f:
        for line in f:
            line = line.rstrip('\r\n')
            if not line or line.startswith('#'):
                continue
            h, _, t = line.partition('\t')
            out[int(h, 16)] = [chr(int(x[2:], 16)) if x.startswith('\\u') else x for x in t.split(' ')]
    return out


if len(sys.argv) > 1 and sys.argv[1] == '--write-en-tokens':
    tk = en_tokens_from_game()
    if tk is None:
        print('russian: no game/resx/gtext.sdb.en')
        sys.exit(1)
    with open(EN_TOKENS, 'w', encoding='utf-8', newline='\n') as f:
        f.write('# The % specifiers and button icons of each English gtext.sdb string that has\n'
                '# any (the USA disc), in order: hash<TAB>tokens, U+0080..U+008F written \\u0082\n'
                '# and so on; not the text. tools/test_russian.py H checks the Russian keeps them.\n'
                '# Made by: py -3 tools/test_russian.py --write-en-tokens (reads game/resx/gtext.sdb.en)\n')
        for h in sorted(tk):
            f.write('%08x\t%s\n' % (h, tok_str(tk[h])))
    print(f'russian: {len(tk)} strings -> {EN_TOKENS}')
    sys.exit(0)


print('A  tsv_read')
with tempfile.TemporaryDirectory() as t:
    p = os.path.join(t, 'ok.tsv')
    write(p, '# comment\n00000001\tАб\\nв\\u0082\n')
    check(russian.tsv_read(p) == {1: 'Аб\nв\x82'}, 'a good line is read')
    for name, body in (('notab', '00000001 text\n'), ('badhash', 'zz\ttext\n'),
                       ('empty', '00000002\t\n')):
        q = os.path.join(t, name + '.tsv')
        write(q, body)
        check(raises(lambda: russian.tsv_read(q), q + ':1') is not None,
              f'{name}: ValueError naming file:line')
    q = os.path.join(t, 'second.tsv')
    write(q, '00000001\tok\n00000002 no tab\n')
    check(raises(lambda: russian.tsv_read(q), q + ':2') is not None, 'the line number is the line')
    q = os.path.join(t, 'latin.tsv')
    with open(q, 'wb') as f:
        f.write(b'00000001\t\xff\xfe\n')
    check(raises(lambda: russian.tsv_read(q), q, 'UTF-8') is not None, 'not UTF-8 names the file')

print('B  movie_subtitles')
saved_movies = russian.MOVIES
try:
    with tempfile.TemporaryDirectory() as t:
        mv = os.path.join(t, 'movies.tsv')
        russian.MOVIES = mv

        def cues(*lines):
            write(mv, ''.join(l + '\n' for l in lines))
            return russian.movie_subtitles()

        check(cues('x\t1.0\t2.0\ttext') == [(russian.name_hash('SUB_x'), '1.00 2.00 text')],
              'a good file gives the key and the cue')
        check(raises(lambda: cues('x\t1.0\t2.0'), mv + ':1') is not None, 'three fields: file:line')
        check(raises(lambda: cues('x\t1.0\t2.0\tt', 'x\tone\t2.0\tt'), mv + ':2') is not None,
              'start not a number: file:line')
        check(raises(lambda: cues(*['x\t%d.0\t%d.5\tt' % (i, i) for i in range(49)]), mv, '49 cues')
              is not None, '49 cues of one movie are refused')
        check(raises(lambda: cues('x\t1.0\t2.0\t' + 'x' * 192), mv + ':1', '192') is not None,
              'a cue of 192 bytes is refused')
        check(raises(lambda: cues('x\t1.0\t2.0\t' + '\\n'.join(['x'] * 5)), mv + ':1', '5 lines')
              is not None, 'a cue of 5 lines is refused')
        ok = cues(*['x\t%d.0\t%d.5\t%s' % (i, i, '\\n'.join(['x' * 47] * 4)) for i in range(48)])
        check(len(ok) == 1 and len(ok[0][1].split('\n')) == 48,
              '48 cues of 191 bytes and 4 lines pass')
finally:
    russian.MOVIES = saved_movies

print('C  the real translations')
try:
    pre = russian.translations()
    check(True, 'translations() reads and checks every TSV')
    check(len(pre[0]) >= 1, 'some .sdb has a translation', str(list(pre[0])))
except ValueError as e:
    check(False, 'translations() reads and checks every TSV', str(e))
try:
    russian.movie_subtitles()
    check(True, 'tools/ru/movies.tsv is within what the port draws')
except ValueError as e:
    check(False, 'tools/ru/movies.tsv is within what the port draws', str(e))

print('D  apply checks the translations before its first write')
names = ('RU', 'MOVIES', 'xbe_patch', 'fonts_apply', 'xbe_variants', 'sdb_apply', 'write_file')
saved = {n: getattr(russian, n) for n in names}
calls = []
try:
    with tempfile.TemporaryDirectory() as t:
        ru = os.path.join(t, 'ru')
        os.mkdir(ru)
        write(os.path.join(ru, 'global_names.py'), 'NAMES = {}\n')
        write(os.path.join(ru, 'gtext.tsv'), '00000001 no tab here\n')
        resx = os.path.join(t, 'resx')
        os.mkdir(resx)
        with open(os.path.join(t, 'default.xbe'), 'wb') as f:
            f.write(b'XBEH' + bytes(60))
        russian.RU = ru
        russian.MOVIES = os.path.join(t, 'no-movies.tsv')

        def xbe_patch(xbe, to_new, dry=False, text_new=None):
            calls.append(('xbe_patch', dry, text_new))
            return 0

        def fonts_apply(r):
            calls.append(('fonts_apply',))
            return 0

        def xbe_variants(xbe):
            calls.append(('xbe_variants',))
            return 0

        def sdb_apply(r, pre, lang='ru'):
            calls.append(('sdb_apply', pre))
            return 0

        def write_file(path, data):
            calls.append(('write_file', path))

        russian.xbe_patch, russian.fonts_apply, russian.xbe_variants = xbe_patch, fonts_apply, xbe_variants
        russian.sdb_apply, russian.write_file = sdb_apply, write_file

        rc = russian.main(['russian.py', 'apply', resx])
        kinds = [c[0] for c in calls]
        check(rc == 1, 'a bad line: apply returns 1', f'rc {rc}')
        check('fonts_apply' not in kinds and not any(c[0] == 'xbe_patch' and not c[1] for c in calls)
              and 'xbe_variants' not in kinds and 'write_file' not in kinds,
              'nothing was written before the refusal', str(calls))

        del calls[:]
        rc = russian.main(['russian.py', 'apply', resx, 'xx'])
        check(rc == 1 and not calls, 'an unknown language: apply returns 1 and does nothing',
              f'rc {rc} {calls}')

        del calls[:]
        write(os.path.join(ru, 'gtext.tsv'), '00000001\tfixed\n')
        rc = russian.main(['russian.py', 'apply', resx])
        kinds = [c[0] for c in calls]
        check(kinds.count('fonts_apply') == 1, 'a good file: the fonts go once', str(calls))
        sd = [c for c in calls if c[0] == 'sdb_apply']
        check(len(sd) == 1 and sd[0][1][0].get('gtext.sdb', (None,))[0] == {1: 'fixed'},
              'sdb_apply gets the translations read before', str(sd))
        check(rc == 0, 'a good file: apply returns 0 (nothing to do here)', f'rc {rc}')

        russian.xbe_variants = lambda xbe: 1
        rc = russian.main(['russian.py', 'apply', resx])
        check(rc == 3, 'a written default.xbe.en/.ru counts: apply returns 3', f'rc {rc}')
finally:
    for n, v in saved.items():
        setattr(russian, n, v)

print('E  a copy of the XBE: earlier Russian, revert')
game = os.path.join(ROOT, 'game')
src = next((p for p in (os.path.join(game, 'default.xbe.en'), os.path.join(game, 'default.xbe'))
            if os.path.isfile(p)), None)


def clear_caches():
    russian._credits_cache.clear()
    russian._earlier_cache.clear()


if src is None:
    print('  SKIP  no game/default.xbe.en or game/default.xbe')
else:
    saved_credit = None
    key0 = next(iter(russian.CREDITS_RU))
    try:
        with tempfile.TemporaryDirectory() as t:
            x = os.path.join(t, 'default.xbe')
            resx = os.path.join(t, 'resx')
            os.mkdir(resx)
            shutil.copyfile(src, x)
            clear_caches()
            if russian.xbe_patch(x, True, dry=True) < 0:
                print('  SKIP  not the image these fixes are for')
            else:
                check(russian.xbe_patch(x, True) >= 0, 'first apply on the copy')
                russian.xbe_variants(x)
                check(os.path.exists(x + '.en') and os.path.exists(x + '.ru'), '.en and .ru written')

                # 0. English strings with the code fixes (apply with English in place)
                strs = russian.xbe_string_sites(x)
                rc = russian.xbe_patch(x, True, text_new=False)
                check(rc == 1, 'text_new=False: strings go back to English, rc 1', f'rc {rc}')
                d = russian.read_file(x)

                def at(va, n):
                    return d[russian.xbe_offset(d, va):][:n]
                check(all(at(va, len(o)) == o for va, o, _ in strs),
                      'text_new=False: every string and credits site is the original')
                check(all(at(va, len(n)) == n for va, _, n in russian.XBE_SITES),
                      'text_new=False: every code site is still the patch')
                rc = russian.xbe_patch(x, True, text_new=False)
                check(rc == 0, 'text_new=False again: rc 0', f'rc {rc}')
                clear_caches()
                check(russian.xbe_patch(x, True) == 1, 'and Russian strings back (text_new=None)')

                # 1. The credits' text changes: the Russian already in the file
                # is still this tool's own (taken from .ru), not another disc.
                saved_credit = russian.CREDITS_RU[key0]
                russian.CREDITS_RU[key0] = saved_credit + ' (тест)'
                clear_caches()
                check(russian.xbe_patch(x, True, dry=True, text_new=False) == 1,
                      'after a CREDITS_RU edit English apply takes the earlier Russian as its own (dry, 1 not -1)')
                check(russian.xbe_patch(x, True, dry=True) == 1,
                      'after a CREDITS_RU edit apply sees its own earlier Russian (dry)')
                check(russian.xbe_patch(x, True) == 1, 'and rewrites it')
                russian.xbe_variants(x)
                russian.CREDITS_RU[key0] = saved_credit
                saved_credit = None
                clear_caches()

                # 2. A site that is neither: revert refuses and keeps .en and .ru.
                d = bytearray(russian.read_file(x))
                o = russian.xbe_offset(d, russian.XBE_TEXT[0][0])
                d[o:o + 4] = b'ZZZZ'
                russian.write_file(x, bytes(d))
                clear_caches()
                rc = russian.main(['russian.py', 'revert', resx])
                check(rc == 1, 'revert on an image it does not know returns 1', f'rc {rc}')
                check(os.path.exists(x + '.en') and os.path.exists(x + '.ru'),
                      'and keeps default.xbe.en and .ru')

                # 3. The Russian file back in place: revert restores and removes them.
                shutil.copyfile(x + '.ru', x)
                clear_caches()
                rc = russian.main(['russian.py', 'revert', resx])
                check(rc == 3, 'revert of the Russian XBE returns 3', f'rc {rc}')
                check(not os.path.exists(x + '.en') and not os.path.exists(x + '.ru'),
                      '.en and .ru are gone')
                clear_caches()
                check(russian.xbe_patch(x, False, dry=True) == 0, 'the XBE is the original again')
    finally:
        if saved_credit is not None:
            russian.CREDITS_RU[key0] = saved_credit
        clear_caches()

print('F  the aligned English set: .en4, the language in place, revert')


def unaligned(ents, slots):
    """An .sdb like the disc's: strings back to back, no alignment, padded to 2048."""
    pool = bytearray()
    table = bytearray(slots * 8)
    for i, h, s in ents:
        struct.pack_into('<II', table, i * 8, h, 12 + len(pool))
        pool += s.encode('utf-16le') + b'\0\0'
    d = struct.pack('<III', 0x5DB, 12 + len(pool), len(ents)) + pool + bytes(table)
    return d + bytes(-len(d) % 2048)


JESSE, RICHARD = 'Jesse, Wasteland Trader', 'Richard, Wasteland Mayor'
JESSE_H = 0x22
names = ('RU', 'MOVIES', 'xbe_patch', 'fonts_apply', 'xbe_variants')
saved = {n: getattr(russian, n) for n in names}
try:
    with tempfile.TemporaryDirectory() as t:
        ru = os.path.join(t, 'ru')
        os.mkdir(ru)
        write(os.path.join(ru, 'global_names.py'),
              'NAMES = {%r: "Джесси, Торговец Пустоши"}\n' % JESSE)
        write(os.path.join(ru, 'gtext.tsv'), '%08x\tДжесси, Торговец Пустоши\n' % JESSE_H)
        resx = os.path.join(t, 'resx')
        lvl = os.path.join(resx, 'c1', 'CRB_1a')
        os.makedirs(lvl)
        with open(os.path.join(t, 'default.xbe'), 'wb') as f:
            f.write(b'XBEH' + bytes(60))
        # 'AB' first: Jesse starts 2 bytes past a multiple of 4, as on the disc
        orig = unaligned([(0, 0x11, 'AB'), (1, JESSE_H, JESSE), (2, 0x33, RICHARD)], russian.table_slots(3))
        gt, lv = os.path.join(resx, 'gtext.sdb'), os.path.join(lvl, 'CRB_1a.sdb')
        for p in (gt, lv):
            with open(p, 'wb') as f:
                f.write(orig)
        russian.RU = ru
        russian.MOVIES = os.path.join(t, 'no-movies.tsv')
        strings_to = []

        def xbe_patch(xbe, to_new, dry=False, text_new=None):
            if not dry:
                strings_to.append(text_new)
            return 0

        russian.xbe_patch, russian.fonts_apply = xbe_patch, lambda r: 0
        russian.xbe_variants = lambda x: 0

        def apply(*lang):
            del strings_to[:]
            return russian.main(['russian.py', 'apply', resx] + list(lang))

        def snap():
            out = {}
            for p in (gt, lv):
                for s in ('', '.en', '.en4', '.ru'):
                    if os.path.exists(p + s):
                        out[p + s] = (russian.read_file(p + s), os.stat(p + s).st_mtime_ns)
            return out

        def body(p):
            return russian.read_file(p)

        check(not russian.sdb_aligned(orig), 'the disc-like test file is not aligned')
        check(russian.sdb_aligned(russian.sdb_write(*russian.sdb_read(orig), 2048)), 'sdb_write output is aligned')
        check(not russian.sdb_aligned(b'junk') and not russian.sdb_aligned(orig[:20]),
              'sdb_aligned: junk and a cut-off file are False, no exception')

        # F1: first apply
        rc = apply()
        check(rc == 3, 'F1 first apply returns 3', f'rc {rc}')
        for p in (gt, lv):
            en, en4 = body(p + '.en'), body(p + '.en4')
            check(en == orig, 'F1 .en is the original bytes')
            check(russian.sdb_aligned(en4), 'F1 .en4 is aligned')
            check(russian.sdb_read(en4) == russian.sdb_read(en), 'F1 .en4 has the same text, slots and hashes as .en')
            check(body(p) == body(p + '.ru') and body(p) != en4, 'F1 the Russian set is in place')
        check(strings_to == [True], 'F1 XBE strings go to Russian', str(strings_to))
        d4 = body(gt + '.en4')
        j = JESSE.encode('utf-16le')
        check(d4.find(j) % 4 == 0 and d4.find(RICHARD.encode('utf-16le')) % 4 == 0,
              'F1 Jesse and Richard start on 4 bytes in .en4')

        # F2: nothing to do
        before = snap()
        rc = apply()
        check(rc == 0, 'F2 second apply returns 0', f'rc {rc}')
        check(snap() == before, 'F2 bytes and mtimes of every file are unchanged')

        # F3: English in place stays English
        for p in (gt, lv):
            shutil.copyfile(p + '.en', p)
        before = snap()
        rc = apply()
        check(rc == 3, 'F3 apply with the disc English in place returns 3', f'rc {rc}')
        check(all(body(p) == body(p + '.en4') for p in (gt, lv)), 'F3 the .en4 set is in place')
        check(all(body(p + '.en') == orig and snap()[p + '.en'] == before[p + '.en'] for p in (gt, lv)),
              'F3 .en is untouched')
        check(strings_to == [False], 'F3 XBE strings stay English', str(strings_to))
        rc = apply()
        check(rc == 0, 'F3 once more returns 0', f'rc {rc}')

        # F4: a translation edit with English in place
        ru_before = body(gt + '.ru')
        write(os.path.join(ru, 'gtext.tsv'), '%08x\tДжесси\n' % JESSE_H)
        rc = apply()
        check(rc == 3, 'F4 a translation edit returns 3', f'rc {rc}')
        check(body(gt + '.ru') != ru_before, 'F4 .ru changed')
        check(body(gt) == body(gt + '.en4'), 'F4 English stays in place')

        # F5: explicit language
        rc = apply('ru')
        check(rc == 3 and all(body(p) == body(p + '.ru') for p in (gt, lv)) and strings_to == [True],
              'F5 apply ... ru puts Russian', f'rc {rc}')
        rc = apply('en')
        check(rc == 3 and all(body(p) == body(p + '.en4') for p in (gt, lv)) and strings_to == [False],
              'F5 apply ... en puts the .en4 set', f'rc {rc}')

        # F6: status counts
        apply('ru')
        ru_names, al, tot = russian.sdb_status(resx)
        check(tot == 2 and al == 2 and ru_names == ['gtext.sdb'], 'F6 Russian in place: aligned == total',
              f'{ru_names} {al}/{tot}')

        # F7: revert
        rc = russian.main(['russian.py', 'revert', resx])
        check(rc == 3, 'F7 revert returns 3', f'rc {rc}')
        check(all(body(p) == orig for p in (gt, lv)), 'F7 the original bytes are back')
        check(not any(os.path.exists(p + s) for p in (gt, lv) for s in ('.en', '.ru', '.en4')),
              'F7 no .en, .ru, .en4 left')
        _, al, tot = russian.sdb_status(resx)
        check(tot == 2 and al < tot, 'F6 after revert: aligned < total', f'{al}/{tot}')

        # F8: a cut-off .en: revert leaves that file's whole set, the rest goes back
        apply()
        with open(lv + '.en', 'r+b') as f:
            f.truncate(20)
        rc = russian.main(['russian.py', 'revert', resx])
        check(rc == 1, 'F8 revert with a cut-off .en returns 1', f'rc {rc}')
        check(all(os.path.exists(lv + s) for s in ('.en', '.ru', '.en4')),
              'F8 the damaged file keeps .en, .ru and .en4')
        check(body(gt) == orig and not any(os.path.exists(gt + s) for s in ('.en', '.ru', '.en4')),
              'F8 the other file is back to the original, its set gone')
finally:
    for n, v in saved.items():
        setattr(russian, n, v)

print('G  the disc\'s .sdb.en made aligned')
gtext_en = os.path.join(game, 'resx', 'gtext.sdb.en')
if not os.path.isfile(gtext_en):
    print('  SKIP  no game/resx/gtext.sdb.en')
else:
    gresx = os.path.join(game, 'resx')
    paths = [p for p in [os.path.join(gresx, n) for n in russian.SDBS] + russian.level_sdbs(gresx)
             if os.path.exists(p + '.en')]
    bad = []
    for p in paths:
        d = russian.read_file(p + '.en')
        ents, slots = russian.sdb_read(d)
        en4 = russian.sdb_write(ents, slots, 2048 if len(d) % 2048 == 0 else 0)
        if not russian.sdb_aligned(en4) or russian.sdb_read(en4) != (ents, slots):
            bad.append(os.path.relpath(p, gresx))
    check(len(paths) > 0 and not bad, f'G {len(paths)} .sdb.en: aligned, same text', str(bad))
    crb = os.path.join(gresx, 'c1', 'CRB_1a', 'CRB_1a.sdb.en')
    if os.path.exists(crb):
        d = russian.read_file(crb)
        d4 = russian.sdb_write(*russian.sdb_read(d), 2048 if len(d) % 2048 == 0 else 0)
        for s in (JESSE, RICHARD):
            e = s.encode('utf-16le')
            pos = [i for i in range(0, len(d4) - len(e), 2) if d4[i:i + len(e)] == e]
            check(pos and all(i % 4 == 0 for i in pos), f'G CRB_1a: {s} starts on 4 bytes in .en4', str(pos))
    else:
        print('  SKIP  no CRB_1a.sdb.en')

print('H  the translation (tools/ru only)')
RU_DIR = os.path.join(ROOT, 'tools', 'ru')


def tsv_lines(path):             # [(line, hash)] of the text lines, as tsv_read reads them
    out = []
    with open(path, encoding='utf-8') as f:
        for n, line in enumerate(f, 1):
            line = line.rstrip('\r\n')
            if line and not line.startswith('#'):
                out.append((n, int(line.partition('\t')[0], 16)))
    return out


gfiles = ([os.path.join(RU_DIR, 'gtext.tsv')] if os.path.exists(os.path.join(RU_DIR, 'gtext.tsv')) else []) \
    + [os.path.join(RU_DIR, 'gtext', f) for f in sorted(os.listdir(os.path.join(RU_DIR, 'gtext')))
       if f.endswith('.tsv')]
other_files = [os.path.join(RU_DIR, n) for n in ('global.tsv', 'deftexte.tsv') if os.path.exists(os.path.join(RU_DIR, n))]


def rel(p):
    return os.path.relpath(p, ROOT)


# H1: translations() takes the last line of a hash silently
dups = []
where = {}                       # hash -> file:line of gtext
for group in ([gfiles], [[f] for f in other_files]):
    for files in group:
        seen = {}
        for p in files:
            for n, h in tsv_lines(p):
                loc = f'{rel(p)}:{n}'
                if h in seen:
                    dups.append(f'{h:08x} {seen[h]} and {loc}')
                seen[h] = loc
                if files is gfiles:
                    where[h] = loc
check(not dups, 'H1 no hash twice (gtext files together; global, deftexte each)', repr(dups[:3]))

# H2: characters the fonts have
texts = []                       # (where, text)
for p in gfiles + other_files:
    for h, t in russian.tsv_read(p).items():
        texts.append((f'{rel(p)} {h:08x}', t))
for k, t in russian.names().items():
    texts.append((f'names {k!r}', t))
for k, t in russian.GTEXT_NEW_KEYS.items():
    texts.append((f'GTEXT_NEW_KEYS {k}', t))
subs = []                        # (movies.tsv:line, text)
with open(os.path.join(RU_DIR, 'movies.tsv'), encoding='utf-8') as f:
    for n, line in enumerate(f, 1):
        line = line.rstrip('\r\n')
        if not line or line.startswith('#'):
            continue
        parts = line.split('\t')
        if len(parts) >= 4:
            subs.append((f'movies.tsv:{n}', parts[3].replace('\\n', '\n')))
texts += subs
bad = []
for w, t in texts:
    odd = sorted({c for c in t if not (c == '\n' or 0x20 <= ord(c) <= 0x7E or c in russian.CP1251
                                       or c in '«»' or 0x80 <= ord(c) <= 0x8F)})
    if odd or any(ord(c) > 0xFF for c in russian.to_game(t)):
        bad.append(f'{w} {odd!r}')
check(not bad, f'H2 {len(texts)} texts: only characters the fonts draw', repr(bad[:3]))

# H3: the 8-bit subtitle path
bad = [w for w, t in subs if any(c in t for c in '«»()')]
check(not bad, f'H3 {len(subs)} subtitles: no guillemets or parentheses', repr(bad[:3]))

# H4: % specifiers in order, button icons, against the English
en = en_tokens_file()
ru_all = {}
for p in gfiles:
    ru_all.update(russian.tsv_read(p))
order, icons_bad, icon85 = [], [], []
for h, t in ru_all.items():
    want, got = en.get(h, []), tokens(t)
    if [x for x in want if x[0] == '%'] != [x for x in got if x[0] == '%']:
        order.append(f'{h:08x} {where.get(h)} {want} -> {got}')
    ic = lambda tl: collections.Counter(x for x in tl if x[0] != '%' and x not in ICON_ART)
    if ic(want) != ic(got):
        icons_bad.append(f'{h:08x} {where.get(h)} {want} -> {got}')
    if ('\x85' in want and re.search('нажм|кноп|курок', t.lower())
            and want.count('\x85') != got.count('\x85')):
        icon85.append(f'{h:08x} {where.get(h)}')
check(not order, f'H4 {len(ru_all)} strings: the order of % specifiers is the English\'s', repr(order[:3]))
check(not icons_bad, 'H4 the button icons are the English\'s', repr(icons_bad[:3]))
check(not icon85, 'H4 the icon U+0085 is kept where the text speaks of pressing', repr(icon85[:3]))

# H5: the fingerprint is the disc's
g = en_tokens_from_game()
if g is None:
    print('  SKIP  H5 no game/resx/gtext.sdb.en')
else:
    f = en_tokens_file()
    diff = sorted(h for h in set(g) | set(f) if g.get(h) != f.get(h))
    check(not diff, "H5 tools/ru/gtext-en-tokens.tsv is the disc's",
          repr([(f'{h:08x}', g.get(h), f.get(h)) for h in diff[:3]]))

# H6: the level names (a save is named after its level, "Go to %s?" shows it)
LEVEL_IDS = ('TUTORIAL TOWN_1a BAR WAREHOUSE_1 WAREHOUSE_2 WAREHOUSE_3 WAREHOUSE_BOSS CRATER_1 '
             'CRATER_2 CRATER_BOSS TOWN_1b TOWN_2 TOWN_3 TOWN_4 TOWN_5 TOWN_6 MILL_1 MILL_2 MILL_3 '
             'MILL_4 MILL_BOSS BRIDGE_1 BRIDGE_2 PIT DOCKS_1 DOCKS_2 DOCKS_3 DOCKS_BOSS VTWAREHOUSE_1 '
             'VTWAREHOUSE_2 VTWAREHOUSE_BOSS RESIDENCE_1 RESIDENCE_2 RESIDENCE_3 RESIDENCE_BOSS GARDEN '
             'FACILITIES_1 FACILITIES_2 FACILITIES_3 FACILITIES_BOSS RUINS_1 RUINS_2 RUINS_3 RUINS_BOSS '
             'LAB_1 LAB_1b LAB_2a LAB_2b LAB_3a LAB_3b LAB_4 LAB_BOSSa LAB_BOSSb CARB_1a CARB_1b CARB_2 '
             'CARB_3 CARB_4 CARB_5 CARB_6').split()
# the gtext strings whose text is a level id (the id is a folder name, TUTORIAL is a path)
LEVEL_ID_TEXT = [int(x, 16) for x in (
    '4484b843 78405ebe 71267b85 867f0af8 867f0afb 867f0afa 3c28f4d6 4efb8682 4efb8681 e879a7dc '
    '78405ebd 1b824eaf 1b824eae 1b824ea9 1b824ea8 1b824eab d72d81eb d72d81e8 d72d81e9 d72d81ee '
    'b630a60a 521cbb57 521cbb54 fd1b1ce9 d28175e7 d28175e4 d28175e5 f67342e5 3315d398 3315d39b '
    'f99f0cb6 4959e4a5 4959e4a6 4959e4a7 d432fd00 89164d5d 95a998d5 95a998d6 95a998d7 01bb5f8e '
    'ec7a7881 ec7a7882 ec7a7883 d2c27642 e0c06c53 23eb9861 a41c580d a41c580e 240c1828 240c182b '
    'e0c06c56 b394da72 b394da71 cc12dfe2 cc12dfe1 f086e37a f086e37b f086e37c f086e37d f086e37e '
    '907524a7').split()]
# The save list keeps 32 bytes of a name (wcstombs at 0x7F9BD) and the save name is "%s %d":
# 32 bytes minus the NUL minus the " N" suffix = 28 characters.
LEVEL_NAME_MAX = 28


def wide_key(s):                 # 0x14C20 widens the id, 0x14BE0 hashes it
    h = 0
    for c in s.encode('latin-1'):
        sar = (h >> 27) | (0xFFFFFFE0 if h & 0x80000000 else 0)
        h = ((h * 0x80104025) & 0xFFFFFFFF) ^ ((sar ^ c) & 0xFFFFFFFF)
    return h


level_keys = [wide_key(i) for i in LEVEL_IDS]
check(wide_key('BAR') == 0xda26aa05 and wide_key('TUTORIAL') == 0xe35ede35
      and len(LEVEL_IDS) == 60 and len(set(level_keys)) == 60,
      'H6 the wide key hash (0x14BE0): BAR -> da26aa05',
      f'{wide_key("BAR"):08x} {wide_key("TUTORIAL"):08x} {len(set(level_keys))}')
miss = [i for i, k in zip(LEVEL_IDS, level_keys) if k not in ru_all]
check(not miss, 'H6 the 60 level names are translated', repr(miss[:5]))
bad = [f'{k:08x} {ru_all[k]!r}' for k in level_keys if k in ru_all
       and (len(russian.to_game(ru_all[k])) > LEVEL_NAME_MAX or '\n' in ru_all[k]
            or '«' in ru_all[k] or '»' in ru_all[k])]
check(not bad, f'H6 a level name fits the save list ({LEVEL_NAME_MAX} characters, no line break or guillemets)',
      repr(bad[:3]))
bad = [f'{h:08x} {where.get(h)}' for h in LEVEL_ID_TEXT if h in ru_all]
check(not bad, 'H6 the level ids stay English (TUTORIAL is a folder)', repr(bad[:3]))

print('I  sdb_insert puts a key where 0x5AA00 looks')


def game_probe(key, n):          # 0x5AA00 (wiki game-data-text-fonts): slot h & (n-1), then
    h, out = key, []             # h = (h << 5) ^ (~h >> 27) on 32 bits, 61 tries in all
    for _ in range(61):
        out.append(h & (n - 1))
        h = ((h << 5) & 0xFFFFFFFF) ^ ((h ^ 0xFFFFFFFF) >> 27)
    return out


def game_find(table, n, key):    # table {slot: hash}
    return next((s for s in game_probe(key, n) if table.get(s) == key), None)


# I1: five strings and a key fit the 16 slots; the key lands on the third slot of its chain.
# The key is the first from 0x0BADF00D whose chain leaves the first slot for another one than
# a probe with ~h >> 26 would (a wrong shift would put the key elsewhere, on a free slot).
def game_probe_alt(key, n):      # the same with the wrong shift
    h, out = key, []
    for _ in range(61):
        out.append(h & (n - 1))
        h = ((h << 5) & 0xFFFFFFFF) ^ ((h ^ 0xFFFFFFFF) >> 26)
    return out


K = 0x0BADF00D
for K in range(0x0BADF00D, 0x0BADF00D + 4096):
    chain = list(dict.fromkeys(game_probe(K, 16)))
    if len(chain) < 3:
        continue
    rest = [s for s in range(16) if s not in chain[:3]][:3]
    busy = set(chain[:2]) | set(rest)
    if next(s for s in game_probe_alt(K, 16) if s not in busy) != chain[2]:
        break
check(len(chain) >= 3 and K != 0x0BADF00D + 4095, 'I1 precondition: a key whose chain the wrong shift would change',
      f'{K:08x} {chain}')
if len(chain) >= 3:
    ents = [(chain[0], 0x101, 'a'), (chain[1], 0x202, 'b'),
            (rest[0], 0x303, 'c'), (rest[1], 0x404, 'd'), (rest[2], 0x505, 'e')]
    out, n = russian.sdb_insert(ents, 16, [(K, 'k')])
    check(n == 16 and out[:5] == ents, 'I1 the table stays, the strings stay', f'{n}')
    check(len(out) == 6 and out[5][:2] == (chain[2], K), 'I1 the key is on the third slot of its chain',
          repr(out[5:]))
    check(game_find({i: h for i, h, _ in out}, 16, K) == chain[2], 'I1 the game finds it')

# I2: eleven keys need 32 slots: every string is placed again
hs = [0x1000 + i * 0x01010101 for i in range(10)]
t16, ents = {}, []
for i, h in enumerate(hs):
    s = next(s for s in game_probe(h, 16) if s not in t16)
    t16[s] = h
    ents.append((s, h, 's%d' % i))
out, n = russian.sdb_insert(ents, 16, [(0xCAFEBABE, 'z')])
tab = {i: h for i, h, _ in out}
check(n == 32 and len(out) == 11 and len(tab) == 11, 'I2 32 slots, every slot its own', f'{n} {len(tab)}')
check(all(game_find(tab, 32, h) is not None for h in hs + [0xCAFEBABE]), 'I2 the game finds all 11')
check(sorted(russian.sdb_read(russian.sdb_write(out, n, 0))[0]) == sorted(out),
      'I2 the file written reads back the same')

# I3: a key that is there already
check(raises(lambda: russian.sdb_insert([(0, 5, 'x')], 4, [(5, 'y')]), 'already in the table') is not None,
      'I3 a key already in the table is refused')

# I4: no free slot is a ValueError, not a StopIteration
try:
    russian.sdb_insert([(i, 0x12345678, 'x') for i in range(200)], 1, [(0x9ABCDEF0, 'y')])
    check(False, 'I4 a full probe chain is a ValueError', 'no exception')
except ValueError as e:
    check('no free slot' in str(e), 'I4 a full probe chain is a ValueError', str(e))
except Exception as e:  # noqa: BLE001
    check(False, 'I4 a full probe chain is a ValueError', type(e).__name__)

# I4b: the same through the extra loop (the table stays): the key's whole chain is taken
def chain_of(y, n):
    return list(dict.fromkeys(game_probe(y, n)))


Y, YN = next((y, n_) for n_ in (16, 32, 64) for y in range(0x40000000, 0x40004000)
             if russian.table_slots(len(chain_of(y, n_)) + 1) == n_)
taken = chain_of(Y, YN)
try:
    russian.sdb_insert([(s_, 0x700 + s_, 'x') for s_ in taken], YN, [(Y, 'y')])
    check(False, 'I4b a full chain in the extra loop is a ValueError', 'no exception')
except ValueError as e:
    check('no free slot' in str(e), 'I4b a full chain in the extra loop is a ValueError', str(e))
except Exception as e:  # noqa: BLE001
    check(False, 'I4b a full chain in the extra loop is a ValueError', type(e).__name__)

print('J  the fonts written into sfx.clp (synthetic clump)')
try:
    import PIL.Image  # noqa: F401
    have_pil = True
except ImportError:
    have_pil = False
if not have_pil or not os.path.exists(russian.font_ttf()):
    print('  SKIP  J no Pillow or no tools/ru/fonts/PT_Sans-Web-Bold.ttf')
else:
    def make_font():
        """A small .fnt as in sfx.clp: 'H' (cap 13 px, as gamefonta) and 'x' (9 px) in white
        on a 256x32 P8 atlas (fmt 0xC044), hard edges, no kerning."""
        w, h = 256, 32
        pal = [0] * 256
        pal[1] = 0xFFFFFFFF
        pal[2] = 0xFF000000
        px = bytearray(w * h)

        def ink(x0, rows, cols):
            for y in rows:
                for x in cols:
                    px[y * w + x0 + x] = 1
        ink(0, range(1, 14), (2, 3, 8, 9))
        ink(0, (7,), range(2, 10))                      # H, box 12x16 at x 0
        ink(16, range(5, 14), range(3, 9))              # x, box 12x16 at x 16
        glyphs = [(ord('H'), 0, 12, 0, 16, 6, 12, -1), (ord('x'), 16, 28, 0, 16, 6, 12, -1)]
        cmap = bytearray(512)
        struct.pack_into('<H', cmap, ord('x') * 2, 1)
        g = 0x14 + len(cmap)
        k = g + 16 * len(glyphs)
        head = struct.pack('<HHIIII', len(glyphs), 8, 0, g, k, k)
        tex = struct.pack('<HHII', w, h, 0xC044, 0x38) + bytes(0x38 - 12)
        return (head + cmap + b''.join(struct.pack('<Hhhhhhhh', *x) for x in glyphs)
                + tex + struct.pack('<256I', *pal) + bytes(px))

    def make_clump(files):
        """A PMLC clump of {name: bytes}: header, the table of contents at sector 1,
        each file from a 4 KB sector of its own; the last file not padded (the end off 4 KB)."""
        slots = russian.table_slots(len(files))
        toc = bytearray(slots * 20)
        body = bytearray()
        names_ = list(files)
        for j, name in enumerate(names_):
            sec = 2 + len(body) // 4096
            hh = russian.name_hash(name)
            i = hh & (slots - 1)
            while struct.unpack_from('<I', toc, i * 20)[0]:
                i = (i + 1) & (slots - 1)
            struct.pack_into('<5I', toc, i * 20, hh, sec, 0, len(files[name]), 0)
            body += files[name] + (bytes(-len(files[name]) % 4096) if j < len(names_) - 1 else b'')
        hdr = struct.pack('<6I', 0x434C4D50, 0, 1, zlib.crc32(toc), len(files), 0)
        return hdr + bytes(4096 - 24) + bytes(toc) + bytes(4096 - len(toc)) + bytes(body), len(toc)

    def up4k(n):
        return n + (-n % 4096)

    fb = make_font()
    files = {n: fb for n in russian.FONTS}
    files['other.bin'] = bytes(range(100))
    orig, tl = make_clump(files)
    with tempfile.TemporaryDirectory() as t:
        resx = os.path.join(t, 'resx')
        os.mkdir(resx)
        clp = os.path.join(resx, 'sfx.clp')
        bak = clp + '.en'

        def put(b):
            with open(clp, 'wb') as f:
                f.write(b)

        def cur():
            return russian.read_file(clp)
        put(orig)

        # J1: the first apply
        r = russian.fonts_apply(resx)
        new = cur()
        j1 = new
        check(r == 1 and os.path.exists(bak), 'J1 first apply returns 1 and keeps sfx.clp.en', f'{r}')
        check(russian.clp_backup(bak) == (len(orig), orig[:24], orig[4096:4096 + tl]),
              'J1 the backup holds the size, header and table of contents')
        check(new[24:4096] == orig[24:4096] and new[4096 + tl:len(orig)] == orig[4096 + tl:],
              'J1 only the header, the table and the end are written')
        try:
            _, _, ntoc, nslots = russian.clp_toc(io.BytesIO(new))
            check(True, 'J1 the new table of contents passes its CRC')
            total = up4k(len(orig))
            ok = True
            for name in russian.FONTS:
                _, (_, sec, _, n, _) = russian.clp_find(ntoc, nslots, name)
                font = russian.Font(new[sec * 4096:][:n])
                codes = {g[0] for g in font.glyphs}
                gi = font.cmap[0xC0 * 2] | (font.cmap[0xC0 * 2 + 1] << 8)
                ok = ok and sec * 4096 >= len(orig) and 0x410 in codes and 0xC0 in codes \
                    and font.glyphs[gi][0] == 0xC0 and font.glyph(ord('H')) == russian.Font(fb).glyph(ord('H'))
                total += up4k(n)
            check(ok, 'J1 each font: after the old end, with the Cyrillic glyphs, cmap[0xC0] set, H kept')
            check(len(new) == total, 'J1 the length is the old end up to 4 KB plus the fonts', f'{len(new)} {total}')
            _, (_, sec, _, n, _) = russian.clp_find(ntoc, nslots, 'other.bin')
            check(new[sec * 4096:][:n] == files['other.bin'], 'J1 the other file is untouched')
        except (ValueError, KeyError, IndexError) as e:
            check(False, 'J1 the new clump reads', repr(e))

        # J2: nothing to do
        snap = (cur(), os.stat(clp).st_mtime_ns, russian.read_file(bak), os.stat(bak).st_mtime_ns)
        r = russian.fonts_apply(resx)
        check(r == 0 and snap == (cur(), os.stat(clp).st_mtime_ns, russian.read_file(bak),
                                  os.stat(bak).st_mtime_ns),
              'J2 the second apply returns 0 and writes nothing', f'{r}')

        # J3: a cut-off apply is finished from the backup
        put(j1[:4096] + orig[4096:4096 + tl] + j1[4096 + tl:])
        r = russian.fonts_apply(resx)
        check(r == 1 and cur() == j1, 'J3a a table written back (CRC fails): apply redoes it', f'{r}')
        put(j1[:up4k(len(orig))])
        r = russian.fonts_apply(resx)
        check(r == 1 and cur() == j1, 'J3b the fonts cut off: apply writes them again', f'{r}')

        # J4: Cyrillic already there and no backup
        os.rename(bak, bak + '.keep')
        r = russian.fonts_apply(resx)
        check(r == -1 and cur() == j1 and not os.path.exists(bak),
              'J4 Cyrillic without sfx.clp.en: -1, nothing written', f'{r}')
        os.rename(bak + '.keep', bak)

        # J5: revert
        r = russian.fonts_revert(resx)
        check(r == 1 and cur() == orig and not os.path.exists(bak),
              'J5 revert puts the clump back byte for byte and removes the backup', f'{r}')
        check(russian.fonts_revert(resx) == 0, 'J5 a second revert does nothing')

        # J6: a damaged backup
        r = russian.fonts_apply(resx)
        with open(bak, 'r+b') as f:
            f.truncate(16)
        check(r == 1 and raises(lambda: russian.fonts_apply(resx), 'damaged') is not None,
              'J6 a damaged backup: apply refuses')
        check(raises(lambda: russian.fonts_revert(resx), 'damaged') is not None,
              'J6 a damaged backup: revert refuses')
        check(cur() == j1, 'J6 sfx.clp is untouched')

print('K  an .sdb in Russian with no .en')
ru_ents = [(0, 1, russian.to_game('Привет, мир')), (1, 2, 'Hello')]
ru_bytes = russian.sdb_write(ru_ents, russian.table_slots(2), 0)
en_ents = [(0, 1, 'Español'), (1, 2, 'Français'), (2, 3, 'Hello')]
en_bytes = russian.sdb_write(en_ents, russian.table_slots(3), 0)
check(russian.sdb_russian(ru_ents) and not russian.sdb_russian(en_ents),
      'K0 two Russian letters in a string make it Russian; Español and Français do not')
with tempfile.TemporaryDirectory() as t:
    p = os.path.join(t, 'gtext.sdb')
    with open(p, 'wb') as f:
        f.write(ru_bytes)
    check(raises(lambda: russian.sdb_one(p, {}), p, 'Russian') is not None,
          'K1 sdb_one refuses a Russian .sdb with no .en')
    check(not any(os.path.exists(p + s) for s in ('.en', '.en4', '.ru')) and russian.read_file(p) == ru_bytes,
          'K1 nothing written')
    with open(p, 'wb') as f:
        f.write(en_bytes)
    try:
        russian.sdb_one(p, {})
        check(russian.read_file(p + '.en') == en_bytes, 'K2 English with Español and Français: .en is the file')
    except ValueError as e:
        check(False, 'K2 English with Español and Français is accepted', str(e))

names = ('RU', 'MOVIES', 'xbe_patch', 'fonts_apply', 'xbe_variants', 'sdb_apply', 'write_file')
saved = {n: getattr(russian, n) for n in names}
calls = []
try:
    for tag, gt_bytes, gt_en, lvl_bytes in (('K3', ru_bytes, False, None), ('K4', en_bytes, True, ru_bytes)):
        with tempfile.TemporaryDirectory() as t:
            ru = os.path.join(t, 'ru')
            os.mkdir(ru)
            write(os.path.join(ru, 'global_names.py'), 'NAMES = {}\n')
            write(os.path.join(ru, 'gtext.tsv'), '00000001\tтест\n')
            resx = os.path.join(t, 'resx')
            os.mkdir(resx)
            with open(os.path.join(t, 'default.xbe'), 'wb') as f:
                f.write(b'XBEH' + bytes(60))
            with open(os.path.join(resx, 'gtext.sdb'), 'wb') as f:
                f.write(gt_bytes)
            if gt_en:
                with open(os.path.join(resx, 'gtext.sdb.en'), 'wb') as f:
                    f.write(gt_bytes)
            if lvl_bytes:
                lv = os.path.join(resx, 'c1', 'TEST')
                os.makedirs(lv)
                with open(os.path.join(lv, 'TEST.sdb'), 'wb') as f:
                    f.write(lvl_bytes)
            russian.RU = ru
            russian.MOVIES = os.path.join(t, 'no-movies.tsv')
            del calls[:]
            russian.xbe_patch = lambda xbe, to_new, dry=False, text_new=None: calls.append(('xbe_patch', dry)) or 0
            russian.fonts_apply = lambda r: calls.append(('fonts_apply',)) or 0
            russian.xbe_variants = lambda xbe: calls.append(('xbe_variants',)) or 0
            russian.sdb_apply = lambda r, pre, lang='ru': calls.append(('sdb_apply',)) or 0
            russian.write_file = lambda path, data: calls.append(('write_file', path))
            rc = russian.main(['russian.py', 'apply', resx])
            kinds = [c[0] for c in calls]
            check(rc == 1 and 'fonts_apply' not in kinds and 'xbe_variants' not in kinds
                  and 'sdb_apply' not in kinds and 'write_file' not in kinds
                  and not any(c[0] == 'xbe_patch' and not c[1] for c in calls),
                  f'{tag} apply refuses before the first write', f'rc {rc} {calls}')
finally:
    for n, v in saved.items():
        setattr(russian, n, v)

print(f'russian: {"OK" if not failures else f"{failures} FAILED"}')
sys.exit(1 if failures else 0)
