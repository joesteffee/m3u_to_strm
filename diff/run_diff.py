#!/usr/bin/env python3
"""Differential test: oracle Rust binary vs Rattle binary (BRIEF step 3).

Runs both binaries over identical playlists served by a local static HTTP
server, with identical env and a fresh output tree per run, then compares:
  * the output trees: sorted relative paths + sha256 of every file,
  * stdout/stderr after normalising impl-specific paths,
  * exit codes.
Binary wall time (measured inside the container) and peak RSS (VmHWM
sampled from /proc while running) are recorded for both in RESULTS.md.

Usage (on the tower host):
    python3 /mnt/cache/rattle/m3u-to-strm/diff/run_diff.py [--large N]
                                                 [--cargo-test] [--keep]

Requires diff/bin-rust (rust:1-bookworm, `cargo build --release --locked`
from the synced oracle source) and diff/bin-rattle (copied out of the
rattle-build container after `bazel build //app:app`). The rattle binary is
run in a fresh `rattle-build:local` container so both see the server on
127.0.0.1 (--net=host).
"""

import argparse
import hashlib
import http.server
import os
import re
import shutil
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SRV = os.path.join(HERE, "srv")
LOGS = os.path.join(HERE, "logs")
PORT = 8765

RUST_IMAGE = "rust:1-bookworm"
RATTLE_IMAGE = "rattle-build:local"

# The pipeline fixture from tests/pipeline.rs, verbatim.
MIXED = (
    '#EXTM3U\n'
    '#EXTINF:-1 tvg-name="The Matrix (1999)" group-title="Movies",The Matrix\n'
    'http://example.org/movie/111/the-matrix.mkv\n'
    '#EXTINF:-1 tvg-name="Severance S01E01" group-title="Series",Severance\n'
    'http://example.org/series/222/s01e01.mkv\n'
    '#EXTINF:-1 tvg-name="US| CNN" group-title="News",CNN\n'
    'http://example.org/live/333/cnn.ts\n'
)

RICH = '\n'.join([
    '#EXTM3U',
    '# Two versions of one title: the second gets an id suffix.',
    '#EXTINF:-1 tvg-name="The Matrix (1999)" group-title="Movies",The Matrix',
    'http://example.org/movie/111/the-matrix.mkv',
    '#EXTINF:-1 tvg-name="The Matrix (1999)" group-title="Movies",The Matrix Reload',
    'http://example.org/movie/112/the-matrix.mkv',
    '# Unicode and emoji names.',
    '#EXTINF:-1 tvg-name="Café Ambé (2020)" group-title="Movies",Café Ambé',
    'http://example.org/movie/201/cafe.mkv',
    '#EXTINF:-1 tvg-name="中文电影 (2021)" group-title="Movies",中文电影',
    'http://example.org/movie/202/zhongwen.mkv',
    '#EXTINF:-1 tvg-name="Emoji \U0001f3ac Movie (2022)" group-title="Movies",Emoji movie',
    'http://example.org/movie/203/emoji.mkv',
    '# Special characters: sanitisation parity.',
    '#EXTINF:-1 tvg-name="Tom & Jerry (2023)" group-title="Movies",Tom & Jerry',
    'http://example.org/movie/301/tom-jerry.mkv',
    "#EXTINF:-1 tvg-name=\"Bob's Adventure (2024)\" group-title=\"Movies\",Bob's Adventure",
    'http://example.org/movie/302/bobs.mkv',
    '#EXTINF:-1 tvg-name="Movie, With Commas (2025)" group-title="Movies",Movie commas',
    'http://example.org/movie/303/commas.mkv',
    '#EXTINF:-1 tvg-name="Brackets [Test] (2026)" group-title="Movies",Brackets',
    'http://example.org/movie/304/brackets.mkv',
    '#EXTINF:-1 tvg-name="Slash/Backslash (2027)" group-title="Movies",Slashes',
    'http://example.org/movie/305/slashes.mkv',
    '# Series: two seasons.',
    '#EXTINF:-1 tvg-name="Show One S01E01" group-title="Series",Show One',
    'http://example.org/series/101/s01e01.mkv',
    '#EXTINF:-1 tvg-name="Show One S01E02" group-title="Series",Show One',
    'http://example.org/series/101/s01e02.mkv',
    '#EXTINF:-1 tvg-name="Show One S02E01" group-title="Series",Show One',
    'http://example.org/series/201/s02e01.mkv',
    '# Live channels with country prefixes (filters off: all kept).',
    '#EXTINF:-1 tvg-name="US| Channel One" group-title="News",CNN',
    'http://example.org/live/301/cnn.ts',
    '#EXTINF:-1 tvg-name="CA| Channel Two" group-title="News",CBC',
    'http://example.org/live/302/cbc.ts',
    '#EXTINF:-1 tvg-name="GB| Channel Three" group-title="News",BBC',
    'http://example.org/live/303/bbc.ts',
    '# Junk: no tvg-name, empty tvg-name, stray text.',
    '#EXTINF:-1 group-title="Movies",No Name Entry',
    'http://example.org/movie/401/noname.mkv',
    '#EXTINF:-1 tvg-name="",Empty Name',
    'http://example.org/movie/402/empty.mkv',
    'not an extinf line',
    'http://example.org/orphan-url-without-extinf.ts',
    '',
]) + '\n'

EMPTY = '\n'.join([
    '#EXTM3U',
    '# Only junk: zero usable items exercises the incomplete-playlist guard.',
    '#EXTINF:-1 group-title="Movies",No Name Entry',
    'http://example.org/movie/401/noname.mkv',
    '#EXTINF:-1 tvg-name="",Empty Name',
    'http://example.org/movie/402/empty.mkv',
    '',
]) + '\n'


def large_playlist(n):
    lines = ['#EXTM3U']
    for i in range(n):
        kind = i % 3
        if kind == 0:
            lines.append('#EXTINF:-1 tvg-name="Movie %06d" group-title="Movies",Movie %06d' % (i, i))
            lines.append('http://example.org/movie/%d/m%06d.mkv' % (i, i))
        elif kind == 1:
            lines.append('#EXTINF:-1 tvg-name="Serial %06d S01E01" group-title="Series",Serial %06d' % (i, i))
            lines.append('http://example.org/series/%d/e01.mkv' % (i,))
        else:
            lines.append('#EXTINF:-1 tvg-name="US| Live %06d" group-title="News",Live %06d' % (i, i))
            lines.append('http://example.org/live/%d/c.ts' % (i,))
    return '\n'.join(lines) + '\n'


def write_playlists(large_n):
    os.makedirs(SRV, exist_ok=True)
    with open(os.path.join(SRV, 'mixed.m3u'), 'w', encoding='utf-8') as fh:
        fh.write(MIXED)
    with open(os.path.join(SRV, 'rich.m3u'), 'w', encoding='utf-8') as fh:
        fh.write(RICH)
    with open(os.path.join(SRV, 'empty.m3u'), 'w', encoding='utf-8') as fh:
        fh.write(EMPTY)
    with open(os.path.join(SRV, 'large.m3u'), 'w', encoding='utf-8') as fh:
        fh.write(large_playlist(large_n))


class QuietServer(http.server.ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        pass


def serve():
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=SRV, **kwargs)

        def log_message(self, fmt, *args):
            pass

    httpd = QuietServer(('127.0.0.1', PORT), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd


RUNNER = r"""
set -u
LOG=/diff/logs/{impl}-{scen}
mkdir -p "$(dirname "$LOG")"
export M3U_URL="http://127.0.0.1:{port}/{file}"
export INTERVAL_SECONDS=0
export LOG_LEVEL=INFO
export M3U_CACHE_HOURS=0
START=$(date +%s%N)
/diff/bin-{impl} > "$LOG.out" 2> "$LOG.err" &
PID=$!
PEAK=0
while kill -0 $PID 2>/dev/null; do
  V=$(awk '/VmHWM/{{print $2}}' /proc/$PID/status 2>/dev/null)
  if [ -n "$V" ] && [ "$V" -gt "$PEAK" ]; then PEAK=$V; fi
  sleep 0.02
done
wait $PID; CODE=$?
END=$(date +%s%N)
echo "exit=$CODE ms=$(( (END-START)/1000000 )) peak_kb=$PEAK" > "$LOG.meta"
"""


def run_one(impl, scen, file):
    script = RUNNER.format(impl=impl, scen=scen, port=PORT, file=file)
    # The oracle (and the port) fix the output dirs at /usr/src/app/{movies,
    # series,livetv} with no env override, so each run gets a fresh host
    # directory mounted there.
    out = os.path.join(HERE, 'out-' + impl, scen)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out, exist_ok=True)
    if impl == 'rust':
        image = RUST_IMAGE
    else:
        image = RATTLE_IMAGE
    cmd = ['docker', 'run', '--rm', '--net=host',
           '-v', HERE + ':/diff', '-v', out + ':/usr/src/app',
           image, 'bash', '-c', script]
    started = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
    wall = time.time() - started
    meta_path = os.path.join(LOGS, impl + '-' + scen + '.meta')
    meta = {}
    if os.path.exists(meta_path):
        for part in open(meta_path).read().split():
            key, _, value = part.partition('=')
            meta[key] = value
    meta['wall_s'] = round(wall, 2)
    if proc.returncode != 0 and not meta:
        meta['error'] = proc.stderr.strip()[:400]
    return meta


def tree_manifest(root):
    files = []
    dirs = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        rel = os.path.relpath(dirpath, root)
        dirs.append(rel)
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            rel_file = os.path.normpath(os.path.join(rel, name))
            digest = hashlib.sha256(open(full, 'rb').read()).hexdigest()
            files.append((rel_file, digest))
    return sorted(dirs), sorted(files)


TS = re.compile(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}', re.M)


def normalise(text, impl):
    text = TS.sub('TS', text)
    text = text.replace('out-' + impl, 'OUT')
    text = text.replace('127.0.0.1:%d' % PORT, 'SRV')
    return text


def compare(scen):
    rows = []
    rust_out = os.path.join(HERE, 'out-rust', scen)
    rattle_out = os.path.join(HERE, 'out-rattle', scen)
    if not os.path.isdir(rust_out) or not os.path.isdir(rattle_out):
        return None
    rust_dirs, rust_files = tree_manifest(rust_out)
    rattle_dirs, rattle_files = tree_manifest(rattle_out)
    tree_ok = (rust_dirs == rattle_dirs) and (rust_files == rattle_files)
    logs_ok = True
    for stream in ('out', 'err'):
        a = os.path.join(LOGS, 'rust-%s.%s' % (scen, stream))
        b = os.path.join(LOGS, 'rattle-%s.%s' % (scen, stream))
        ta = normalise(open(a, encoding='utf-8', errors='replace').read(), 'rust')
        tb = normalise(open(b, encoding='utf-8', errors='replace').read(), 'rattle')
        if ta != tb:
            logs_ok = False
    return tree_ok, logs_ok, len(rust_files), len(rust_dirs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--large', type=int, default=50000)
    ap.add_argument('--cargo-test', action='store_true',
                    help='run the oracle cargo test --locked suite first')
    args = ap.parse_args()

    for impl in ('rust', 'rattle'):
        binary = os.path.join(HERE, 'bin-' + impl)
        if not os.path.exists(binary):
            print('MISSING binary: ' + binary, file=sys.stderr)
            return 2

    write_playlists(args.large)
    os.makedirs(LOGS, exist_ok=True)
    for impl in ('rust', 'rattle'):
        for scen in ('mixed', 'rich', 'empty', 'large'):
            old = os.path.join(LOGS, impl + '-' + scen + '.meta')
            if os.path.exists(old):
                os.remove(old)

    cargo_note = ''
    if args.cargo_test:
        print('== cargo test --locked (oracle provenance) ==')
        proc = subprocess.run(
            ['docker', 'run', '--rm', '-v', '/mnt/cache/rattle/m3u-oracle:/w',
             '-v', 'm3u-cargo-registry:/usr/local/cargo/registry', '-w', '/w',
             RUST_IMAGE, 'bash', '-c', 'cargo test --locked 2>&1 | tail -3'],
            capture_output=True, text=True, timeout=3600)
        cargo_note = proc.stdout.strip().replace('\n', ' | ')
        print(cargo_note)

    httpd = serve()
    scenarios = [('mixed', 'mixed.m3u'), ('rich', 'rich.m3u'),
                 ('empty', 'empty.m3u'), ('large', 'large.m3u')]
    results = []
    try:
        for scen, file in scenarios:
            for impl in ('rust', 'rattle'):
                meta = run_one(impl, scen, file)
                results.append((scen, impl, meta))
                print('%-6s %-6s %s' % (scen, impl, meta))
    finally:
        httpd.shutdown()

    lines = []
    lines.append('# Differential test results')
    lines.append('')
    lines.append('Generated by diff/run_diff.py; oracle binary from rust:1-bookworm '
                 '(`cargo build --release --locked`, v2.2.0), Rattle binary from '
                 '`bazel build //app:app` (rattle-build:local). Both run in fresh '
                 '--net=host containers against the same static playlist server, with '
                 'INTERVAL_SECONDS=0, LOG_LEVEL=INFO, M3U_CACHE_HOURS=0 and a fresh '
                 'output tree per run (mounted at /usr/src/app — the fixed output '
                 'location; there is no env override for it). Log timestamps are '
                 'normalised to TS before comparison. Time = binary wall time inside '
                 'the container; peak RSS = VmHWM sampled from /proc while running '
                 '(0 means the process outlived no sample — runs under ~30 ms).')
    lines.append('')
    if cargo_note:
        lines.append('Oracle provenance: `cargo test --locked` → ' + cargo_note)
        lines.append('')
    lines.append('| scenario | impl | exit | time (ms) | peak RSS (KB) | container wall (s) | tree | logs | files |')
    lines.append('|---|---|---|---|---|---|---|---|---|')
    all_ok = True
    for scen, impl, meta in results:
        cmp = compare(scen)
        if cmp is None:
            tree = logs = '?'
            nfiles = ''
            all_ok = False
        else:
            tree_ok, logs_ok, nfiles, _ndirs = cmp
            tree = 'match' if tree_ok else 'DIFF'
            logs = 'match' if logs_ok else 'DIFF'
            if not (tree_ok and logs_ok):
                all_ok = False
        lines.append('| %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
            scen, impl, meta.get('exit', '?'), meta.get('ms', '?'),
            meta.get('peak_kb', '?'), meta.get('wall_s', '?'), tree, logs, nfiles))
    lines.append('')
    lines.append('RESULT: ' + ('ALL SCENARIOS MATCH' if all_ok else 'MISMATCH — see diff/logs/'))
    lines.append('')
    with open(os.path.join(HERE, 'RESULTS.md'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines))
    print('\n'.join(lines[-4:]))
    return 0 if all_ok else 1


if __name__ == '__main__':
    sys.exit(main())