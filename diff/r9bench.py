#!/usr/bin/env python3
"""R9 bench: repeat-pass timing at scale, Rust vs Rattle.

Writes an N-entry playlist with the reviewer's `base()` mix (half movies,
quarter series, quarter live), runs the binary twice against ONE output
tree in one container (pass 1 builds, pass 2 repeats), and prints per-pass
wall time + peak RSS plus a tree hash after each pass. With both impls the
final trees are compared for identity, so the bench also proves the repeat
pass changed nothing.

Temporary PROF lines from an instrumented binary (bin-rattle-prof) land in
the pass .err files under logs/ and are not parsed here. With --triple a
third pass runs the reviewer's `bigv` shape (version bump + every 40th
entry dropped, REMOVE_ORPHANED=true) and the padded fixtures are used for
all three passes; the final cross-impl tree comparison then covers the
removal result.

Usage: python3 r9bench.py [--prof] [--triple] [n]   (default: both impls, 80000)
Env:   R9_RATTLE_BIN overrides the rattle binary name (default bin-rattle).
"""

import os
import random
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from run_diff import PORT, RATTLE_IMAGE, RUST_IMAGE, SRV, serve  # noqa: E402

LOGS = os.path.join(HERE, 'logs')


def ent(name, url, g='X'):
    return '#EXTINF:-1 tvg-name="%s" group-title="%s",%s\n%s\n' % (name, g, name, url)


def base(n, ver=0, drop=0):
    # Same generator as the reviewer's edge_diff.py base() (seed 1),
    # including the ver/drop knobs the removal-pass fixture uses.
    r = random.Random(1)
    b = 'http://127.0.0.1:%d' % PORT
    o = '#EXTM3U\n'
    for i in range(n):
        if drop and i % drop == 0:
            continue
        v = '?v=%d' % ver if ver and i % 9 == 0 else ''
        k = i % 4
        if k < 2:
            o += ent('EN - Movie %d (%d)' % (i // 3, 1990 + i % 30),
                     '%s/movie/u/p/%d.mkv%s' % (b, i, v))
        elif k == 2:
            o += ent('Show %d S%02dE%02d' % (i // 40, i // 7 % 4 + 1, i % 30),
                     '%s/series/u/p/%d.mp4%s' % (b, i, v))
        else:
            o += ent('%s Chan %d' % (r.choice(['US|', 'UK| ', 'CA|', 'FR|', 'usa|', '']), i),
                     '%s/live/u/p/%d.ts' % (b, i))
    return o


def pad(text):
    # Same padding as the reviewer's edge_diff.py pad(): a 220-char tvg-logo
    # on every entry, so the 225k fixture is ~80 MB like the `big` scenario.
    return text.replace(
        'group-title="X"',
        'tvg-id="" tvg-logo="http://img.example/' + 'a' * 220 + '.png" group-title="X"')


RUN = r"""
set -u
export M3U_URL="http://127.0.0.1:{port}/{file}"
export INTERVAL_SECONDS=0
export LOG_LEVEL=INFO
export M3U_CACHE_HOURS=0
run_pass() {{
  P=$1
  S=$(date +%s%N)
  /diff/{bin} --once > /diff/logs/r9-{impl}-p$P.out 2> /diff/logs/r9-{impl}-p$P.err &
  pid=$!
  pk=0
  while kill -0 $pid 2>/dev/null; do
    v=$(awk '/VmHWM/{{print $2}}' /proc/$pid/status 2>/dev/null)
    if [ -n "$v" ] && [ "$v" -gt "$pk" ]; then pk=$v; fi
    sleep 0.05
  done
  wait $pid; code=$?
  E=$(date +%s%N)
  echo "exit=$code ms=$(( (E-S)/1000000 )) peak_kb=$pk" > /diff/logs/r9-{impl}-p$P.meta
  (cd /usr/src/app && find . -type f -print0 | sort -z | xargs -0r sha256sum; find . -type d | sort) | sha256sum > /diff/logs/r9-{impl}-p$P.tree
}}
run_pass 1
run_pass 2
{extra}
"""


def meta(impl, p):
    path = os.path.join(LOGS, 'r9-%s-p%d.meta' % (impl, p))
    if not os.path.exists(path):
        return {}
    out = {}
    for part in open(path).read().split():
        key, _, value = part.partition('=')
        out[key] = value
    return out


def tree(impl, p):
    path = os.path.join(LOGS, 'r9-%s-p%d.tree' % (impl, p))
    return open(path).read().strip() if os.path.exists(path) else None


def main():
    args = sys.argv[1:]
    prof = '--prof' in args
    triple = '--triple' in args
    args = [a for a in args if a not in ('--prof', '--triple')]
    n = int(args[0]) if args else 80000
    impls = ['rust', 'rattle']

    os.makedirs(SRV, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
    file = 'r9-%d.m3u' % n
    content = base(n)
    if triple:
        content = pad(content)
    with open(os.path.join(SRV, file), 'w', encoding='utf-8') as fh:
        fh.write(content)
    file2 = 'r9-%d-v2.m3u' % n
    extra = ''
    if triple:
        # Removal pass: the reviewer's `bigv` shape — version bump on every
        # 9th URL, every 40th entry dropped, REMOVE_ORPHANED=true.
        with open(os.path.join(SRV, file2), 'w', encoding='utf-8') as fh:
            fh.write(pad(base(n, ver=2, drop=40)))
        extra = ('export M3U_URL="http://127.0.0.1:%d/%s"\n'
                 'export REMOVE_ORPHANED=true\n'
                 'run_pass 3\n') % (PORT, file2)

    httpd = serve()
    trees = {}
    try:
        for impl in impls:
            if impl == 'rust':
                bin_name = 'bin-rust'
                image = RUST_IMAGE
            else:
                bin_name = os.environ.get('R9_RATTLE_BIN',
                                          'bin-rattle-prof' if prof else 'bin-rattle')
                image = RATTLE_IMAGE
            out = os.path.join(HERE, 'out-r9', impl)
            shutil.rmtree(out, ignore_errors=True)
            os.makedirs(out)
            script = RUN.format(port=PORT, file=file, impl=impl,
                                bin=bin_name, extra=extra)
            cmd = ['docker', 'run', '--rm', '--net=host',
                   '-v', HERE + ':/diff', '-v', out + ':/usr/src/app',
                   image, 'bash', '-c', script]
            started = time.time()
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  timeout=14400)
            wall = time.time() - started
            m1, m2 = meta(impl, 1), meta(impl, 2)
            t1, t2 = tree(impl, 1), tree(impl, 2)
            trees[impl] = t2
            same = (t1 is not None and t1 == t2)
            print('%-7s pass1 %s pass2 %s wall=%.1fs rc=%d repeat_tree_unchanged=%s'
                  % (impl, m1, m2, wall, proc.returncode, same), flush=True)
            if triple:
                m3, t3 = meta(impl, 3), tree(impl, 3)
                trees[impl] = t3 if t3 is not None else t2
                print('%-7s pass3 %s removal_tree_changed=%s'
                      % (impl, m3, t2 != t3), flush=True)
            if proc.returncode != 0 and proc.stderr:
                print(proc.stderr[-400:], flush=True)
        if 'rust' in trees and 'rattle' in trees:
            print('final trees identical: %s'
                  % (trees['rust'] == trees['rattle']), flush=True)
    finally:
        httpd.shutdown()


if __name__ == '__main__':
    main()