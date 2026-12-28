# Port status

STATE: IN PROGRESS

Last updated: 2026-12-27 16:28 (step 2 DONE: app/main ported + verified on tower — flags,
exit codes, https startup rejection, --explain format, USAGE byte-identical; 230 tests.
Next: step 3, differential test).
**Keep this file under 150 lines.** Rereading a long file is what makes each step slow. Record
only state, next step, unproved items, regressions and commands here. Put long notes in HISTORY.md
and do not read that file in full.

## Done (15/15 test targets, 230 tests, suite rerun uncached 2026-12-27 16:28)

policy 6, media_url 9, pytext 3, naming 37 (192 parity cases), config 15 (184 parity cases +
CountryRule label/codes), playlist 15, paths 9 (12 parity cases), log 19, fsx 7, httpcommon 10,
httpclient 15 (vendored engine), http 15 (pure core: query_string, reason, Utf8Stream; transport
half: get_text, fetch_to_file, error_text, io_text over //httpclient — 10 transport tests incl.
https rejection, 21 MB streaming download, redirect chain, utf-8 rejection).
emby 16 (Emby library client: item lookup by container path, per-item + library refresh, orphan
cleanup, parallel notify/delete on `thread::scope` with an `AtomicUsize` work counter; hand-rolled
JSON scanner; requests via `//httpclient` `open_stream_method`, GET/POST/DELETE).
strm 12 (port of src/strm.rs: .strm destination + naming — plain name for the first version,
`<title> [<id>].strm` once two versions of a title exist; id/name logic, dir creation, atomic
write, literal prefix match).
runner 41 (steps 1a-1e — production port COMPLETE: `Category`, `layout`, `CategoryReport`,
`report` from src/runner.rs 219-278, `find_file_with_url` + `process_category` from 280-365,
`cleanup_orphaned` + `cleanup_empty_dirs` from 368-446, `download` from 49-95, `process` from
98-220 + `run_cycle` from 43-46; `folders_for`/`Stats` skipped per plan; deviations 1-13 in the
lib.rt header; `BTreeSet<String>`/`Vec<String>` path sets, `&Logger`-based report/warn, oracle
fixtures "The Matrix (1999)" / "Severance S01E01" pinned; limit warning, orphan-guard, download,
and full-pipeline texts checked against the oracle) + ALL 21 `tests/pipeline.rs` tests (step 1f:
mock-server support + Harness in lib.rt; TcpListener thread, Arc<Mutex> state, set_modified cache
aging, Emby healthy/broken modes, "500" download-error text all proved).
app (step 2 — src/main.rs ported, verified on tower): --help USAGE byte-identical (1581 B),
--version, unknown arg → 2, missing M3U_URL → 2, https M3U_URL → 2 at startup (BRIEF risk 2,
new message), --explain format matches; `main() -> u8` + io::write(1|2) (no ExitCode/print!
macros); deviations 1-8 in main.rt header.
`loopprobe` = proved loop cores.

Deduplication was removed from the Rust source (2.2.0). Do not port it or EMBY_NATIVE_PATHS.

## Next (in order)

**Why the last run stalled (reviewer, 2026-12-27 02:45):** six hours went into reading, no line was
written. Memory filled up, was lost, and the same files were read again. So:
- Read `wiki/crate-apis.md` (all signatures) and the one part of `src/runner.rs` you are porting.
  Do not reread the other crates or search the Rattle library first. Let the compiler tell you.
- Write a file within your first 10 tool calls. Build and **commit after every step below**.

1. runner, in `rattle/runner/` (`strm/BUILD.bazel` is the template), one step per commit:
   a. DONE (2026-12-27): BUILD + `Category`, `layout`, `CategoryReport`, `report`
      (runner.rs 219-278), 5/5 tests; `BTreeSet<String>` path sets as planned; deviations
      1-7 in the lib.rt header.
   b. DONE (2026-12-27): `find_file_with_url`, `process_category` (280-365), 10/10 tests;
      deviations 8-10 added (`&Vec<Item>`/`&Category`/`&mut BTreeSet<String>` params, index
      loops, `opt_str` helper, lossy `path_str` join).
   c. DONE (2026-12-27): `cleanup_orphaned`, `cleanup_empty_dirs` (368-446), 13/13 tests;
      deviation 11 added; `policy::too_many_orphans` guard tested with 55-of-60 missing at 10%.
   d. DONE (2026-12-27): `download` (49-95), 16/16 tests; deviation 12 added; f64 `{:.1}` age
      formatting, `SystemTime`/`fs::metadata`, and `fetch_to_file` all proved on first build.
   e. DONE (2026-12-27): `process` (98-220) + `run_cycle` (43-46), runner 20/20; deviation 13;
      playlist crate +`log_summary`/`join_strings` (15/15). `parse` classifies by URL path.
   f. DONE (2026-12-27): all 21 `tests/pipeline.rs` tests ported (1f.1 support+Harness,
      1f.2 cleanup/limit/country, 1f.3 Emby+failure+media_url_base), 41/41 runner.
2. DONE (2026-12-27): app/main — `rattle/app/` port of src/main.rs; flags/messages/exit codes
   verified on tower; https rejected at startup (exit 2); config +CountryRule::label/codes.
3. Differential test: Rust binary (rust:1-bookworm, `cargo test --locked`) against Rattle on the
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
  `&char`; a bare `-> &str` return needs `&'static str`. `ghost` is a keyword — not a valid
  variable name.
- `read_dir` (fs/directory.rt:40) is a lazy iterator of `io::Result<DirEntry>`.
- Run `bazel test` after each part, keep output short, and port the Rust tests first.
- Tower has several bazel output folders: check that the test names in a log are ours.
- Every crate starts with `#![targets("x86_64-linux")]` + `#![dialect(Rust)]`. `dialect(Rust)`
  sets `unconfined_by_default`, so IO-doing calls need no `#[unconfined]`; without it every IO
  caller fails "may do any IO". It also switches `std::sync::Mutex` to the Rust-dialect one.
- User structs are LINEAR (not implicitly droppable): add `#[derive(Drop)]` when a value escapes
  its scope or the struct holds references. (`Config` needed none — all-owned fields; `Emby`
  holding `&Config`/`&Logger` did. Std types drop fine.)
- A function taking a closure by value needs `F: Fn(&T) -> R + Sync + Unconditional + Drop`
  (`Unconditional` = no `requires`; `Drop` because `Fn` calls borrow, never consume, the closure).
- Under `dialect(Rust)`, `Mutex::lock()`/`into_inner()` return `Result<_, PoisonError<_>>` (never
  actually poisoned): use the log crate's `match lock() { Ok(g) => g, Err(p) => p.into_inner() }`.
  `AtomicUsize` + `Ordering::Relaxed` live in `std::sync::atomic`; `thread::scope`/`spawn` work
  (spawn needs `T: Send + Drop` and a `logic l` level param, supplied automatically at call sites).

## Regressions

- TLS/https: the vendored HTTP engine (`//httpclient`) is http:// only — its `prepare()`
  rejects https with "only http:// upstreams are supported (TLS is not implemented)". The
  oracle's `src/http.rs` uses ureq, which DOES support https, so this is a real regression
  against the oracle. The production upstream is plain http:// (no TLS needed for parity).
  Per the BRIEF: reject https with a clear error, never fall back silently. WIRED AND TESTED
  at the http level (`https_is_rejected_with_a_clear_error_and_never_falls_back` covers both
  `get_text` and `fetch_to_file`; nothing is contacted — prepare() rejects before any socket).
  The BRIEF's "at startup" check landed with app/main (step 2): https M3U_URL → exit 2 before
 any work.

## Blockers

(none)

## Test commands

- Sync: `cd rattle && COPYFILE_DISABLE=1 tar cf - app policy media_url pytext naming config playlist paths loopprobe probe smoke log fsx httpcommon httpclient http emby strm runner MODULE.bazel .bazelrc .bazelversion | ssh -o BatchMode=yes tower 'tar xf - -C /mnt/cache/rattle/m3u-to-strm'` (use `COPYFILE_DISABLE=1` to avoid macOS `._*` AppleDouble files; the crates land at the TOP level of the build copy, not under a `rattle/` subdir)
- Full suite: `ssh tower 'docker exec -w /work/m3u-to-strm rattle-build bash -c "export
  PATH=/root/.cargo/bin:/usr/local/bin:\$PATH; bazel test //... --nocache_test_results
  2>&1 | tail -6"'`
  → "Executed 15 out of 15 tests: 15 tests pass" (policy 6, media_url 9, pytext 3, naming 37,
  config 15, playlist 15, paths 9, log 19, fsx 7, httpcommon 10, httpclient 15, http 15,
  emby 16, strm 12, runner 41); `bazel build //app:app` builds the binary (no tests by design).
  With `--test_output=all` it prints `ok <crate>::<test>` per test; the theorem step re-proves
  the next_wait bounds + orphan guard. Several bazel output bases exist on tower — verify a
  log's test names are ours before trusting a count.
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