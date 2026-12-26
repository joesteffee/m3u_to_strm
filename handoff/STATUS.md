# Port status

STATE: IN PROGRESS

Last updated: 2026-12-26 15:22 (http transport half done; reviewer had shortened this file —
details in handoff/HISTORY.md).
**Keep this file under 150 lines.** Rereading a long file is what makes each step slow. Record
only state, next step, unproved items, regressions and commands here. Put long notes in HISTORY.md
and do not read that file in full.

## Done (12/12 test targets, 157 tests, suite rerun uncached 2026-12-26 15:15)

policy 6, media_url 9, pytext 3, naming 37 (192 parity cases), config 14 (184 parity cases),
playlist 13, paths 9 (12 parity cases), log 19, fsx 7, httpcommon 10, httpclient 15 (vendored
engine), http 15 (pure core: query_string, reason, Utf8Stream; transport half: get_text,
fetch_to_file, error_text, io_text over //httpclient — 10 transport tests incl. https
rejection, 21 MB streaming download, redirect chain, utf-8 rejection).
`loopprobe` = proved loop cores.

Deduplication was removed from the Rust source (2.2.0). Do not port it or EMBY_NATIVE_PATHS.

## Next (in order)

1. emby client. 2. strm. 3. runner. 4. app/main — includes the BRIEF's "reject https URLs at
   startup" check (the engine-backed http functions already reject https with a clear error,
   wired and tested; the startup check belongs to the app entry point).
5. Differential test: Rust binary (rust:1-bookworm, `cargo test --locked`) against Rattle on the
   same fixtures plus a large generated playlist. Output trees byte-identical; record time and
   memory for both. The proved cores copy each line, so check that large playlists stay fast.

Commit after each finished part and carry on. End only when all is DONE or BLOCKED. Never push or
touch main. No credentials or provider hostnames in any file, comments included (public repo).

## Proved

- `policy::next_wait` both bounds; `policy::too_many_orphans`.
- `loopprobe`: `chars_start_with`, `attr_value_range`, `bytes_contains`, called by production.

## Not proved (keep this list honest)

- `playlist::parse` as a whole. `parse_walk` is a model only. String building and `&str`
  conversions around the cores; `py_trim`, `py_split_lines`.
- `Utf8Stream` termination and bounds: BRIEF asks for this. Tested only. Try the loopprobe
  method on its index-only byte scan before the differential test, and record the attempt.
- Safe names: `safe_filename("..")` returns "..", as in Rust. The owner has been asked.
- paths, log, naming, config, media_url and all IO code: tested, not proved.

Never weaken a contract, add an axiom, use `proved = False`, or skip a test to get green.

## Rattle notes

- `panic!` arguments are format strings; `str` methods such as `eq_ignore_ascii_case` take
  `&char`; a bare `-> &str` return needs `&'static str`.
- `read_dir` (fs/directory.rt:40) is a lazy iterator of `io::Result<DirEntry>`.
- Run `bazel test` after each part, keep output short, and port the Rust tests first.
- Tower has several bazel output folders: check that the test names in a log are ours.

## Regressions

- TLS/https: the vendored HTTP engine (`//httpclient`) is http:// only — its `prepare()`
  rejects https with "only http:// upstreams are supported (TLS is not implemented)". The
  oracle's `src/http.rs` uses ureq, which DOES support https, so this is a real regression
  against the oracle. The production upstream is plain http:// (no TLS needed for parity).
  Per the BRIEF: reject https with a clear error, never fall back silently. WIRED AND TESTED
  at the http level (`https_is_rejected_with_a_clear_error_and_never_falls_back` covers both
  `get_text` and `fetch_to_file`; nothing is contacted — prepare() rejects before any socket).
  The BRIEF's "at startup" check lands with app/main (Next 4).

## Blockers

(none)

## Test commands

- Sync: `cd rattle && COPYFILE_DISABLE=1 tar cf - policy media_url pytext naming config playlist paths loopprobe probe smoke log fsx httpcommon httpclient http MODULE.bazel .bazelrc .bazelversion | ssh -o BatchMode=yes tower 'tar xf - -C /mnt/cache/rattle/m3u-to-strm'` (use `COPYFILE_DISABLE=1` to avoid macOS `._*` AppleDouble files; the crates land at the TOP level of the build copy, not under a `rattle/` subdir)
- Full suite: `ssh tower 'docker exec -w /work/m3u-to-strm rattle-build bash -c "export
  PATH=/root/.cargo/bin:/usr/local/bin:\$PATH; bazel test //... --nocache_test_results
  2>&1 | tail -6"'`
  → "Executed 12 out of 12 tests: 12 tests pass" (policy 6, media_url 9, pytext 3, naming 37,
  config 14, playlist 13, paths 9, log 19, fsx 7, httpcommon 10, httpclient 15, http 5).
  With `--test_output=all` it also prints `ok <crate>::<test>` per test; the theorem step
  re-proves the next_wait bounds and the orphan guard. Per-crate test logs: locate with
  `find /root/.cache/bazel -name test.log -path *<crate>_test* | head -1` — but NOTE: multiple
  bazel output bases exist (other projects build on this tower), so verify the log's test
  names are actually ours before trusting a count.
- Naming generator (re-run after editing `src/naming.rs` or `tests/fixtures/parity.json`):
  `python3 rattle/naming/tools/gen_parity.py` — extracts all 18 patterns verbatim and all 192
  naming fixture cases into the two marker-delimited generated sections of
  `rattle/naming/src/lib.rt`; idempotent (verified byte-identical re-run).
- Loop-proof crate (no tests; theorem-checked library): `ssh tower 'docker exec -w
  /work/m3u-to-strm rattle-build bash -c "export PATH=/root/.cargo/bin:/usr/local/bin:\$PATH;
  bazel build //loopprobe 2>&1 | tail -3"'` → "Build completed successfully, 3 total actions".
  Negative control: break a `loop-<var>-measure` in `loopprobe/proofs/Invariants.antt` (make
  it increase, e.g. `λ now. now.i`) → the build must fail on that loop's `-smaller` goal;
  restore afterwards. Keep backups OUT of `proofs/` (only `.antt` files allowed there — a
  stray `.bak` fails `_check_proofs_folder()`); use `/tmp`.
- `bazel run //probe:probe` → "ALL PASS".