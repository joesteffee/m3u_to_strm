#!/usr/bin/env python3
"""Scaling probe: time the Rattle binary on growing playlists.

Generates playlists of N entries (same movie/series/live mix as the large
differential fixture), runs the Rattle binary in a rattle-build:local
container with the same env as run_diff.py, and prints wall time per N so
linear vs quadratic scaling is visible.

Usage: python3 scale.py [10000 25000 50000]
"""

import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from run_diff import PORT, RATTLE_IMAGE, RUNNER, SRV, large_playlist, serve  # noqa: E402


def run_one(n):
    file = 'scale%d.m3u' % n
    with open(os.path.join(SRV, file), 'w', encoding='utf-8') as fh:
        fh.write(large_playlist(n))
    scen = 'scale%d' % n
    out = os.path.join(HERE, 'out-scale', str(n))
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out, exist_ok=True)
    script = RUNNER.format(impl='rattle', scen=scen, port=PORT, file=file)
    cmd = ['docker', 'run', '--rm', '--net=host',
           '-v', HERE + ':/diff', '-v', out + ':/usr/src/app',
           RATTLE_IMAGE, 'bash', '-c', script]
    started = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=7200)
    wall = time.time() - started
    meta_path = os.path.join(HERE, 'logs', 'rattle-' + scen + '.meta')
    meta = {}
    if os.path.exists(meta_path):
        for part in open(meta_path).read().split():
            key, _, value = part.partition('=')
            meta[key] = value
    print('N=%-7d wall=%.1fs %s exit=%d' % (n, wall, meta, proc.returncode),
          flush=True)
    return wall


def main():
    sizes = [int(x) for x in sys.argv[1:]] or [10000, 25000, 50000]
    httpd = serve()
    try:
        for n in sizes:
            run_one(n)
    finally:
        httpd.shutdown()


if __name__ == '__main__':
    main()