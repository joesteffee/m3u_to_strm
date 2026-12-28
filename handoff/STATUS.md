# Handoff status — Rattle port of m3u_to_strm

STATE: IN PROGRESS

## Review of 2026-12-27: DONE was not accepted. Fix these, in order, one commit each
Your 230 tests and four comparison scenarios pass. A wider comparison, `diff/edge_diff.py`, found
real defects. It is on Tower as `/mnt/cache/rattle/review/edge_diff.py`; run it as
`cd /mnt/cache/rattle/review && python3 edge_diff.py http keepold chunksplit edge`.
After each build, copy your binary first:
`docker exec rattle-build bash -c 'cp -fL /work/m3u-to-strm/bazel-bin/app/app /work/review/bin/rattle'`.
Do not edit the harness or `bin/rust`. Add a unit test for every fix, and check it fails without it.

- [ ] R1 (data loss) `rattle/httpclient/src/lib.rt`, `pipe_to`, chunked branch, the last `else`:
      when the CRLF after a chunk is not in `buf` yet, `read_more` can return the CRLF AND the start
      of the next chunk, and `remove_front(&mut buf, leftover)` throws all of it away. Result: 82 of
      2000 entries kept, exit 0. Read until `buf.len() >= want + 2`, return an error on EOF, check
      the two bytes are CRLF, and remove exactly `want + 2` bytes. Test: `chunksplit`. The unit test
      server must send the chunk data, flush, pause 30 ms, then send CRLF plus the next chunk.
- [ ] R2 (data loss) `pipe_to`, plain branch: EOF returns Ok even when fewer bytes arrived than
      Content-Length promised, so a cut-off playlist is saved as good. Count bytes and return
      `response body closed before all bytes were read` as the error text. Stop reading once the
      promised length has arrived. `parse_response` has the same gap for short bodies, and
      `decode_chunked` must also reject a missing CRLF. Tests: `http` step 7, `keepold` step 3.
- [ ] R3 `rattle/app/src/main.rt`: an https EMBY_SERVER_URL must exit 2 at startup with a clear
      error, like M3U_URL. Compare the scheme without regard to case for both (`HTTPS://`).
- [ ] R4 Missing debug lines in `rattle/playlist` (see `src/playlist.rs` lines 50-105): "Playlist has
      N total lines", "Skipping item without tvg-name", "Found movie", "Found series", "Filtered live
      TV channel". Build the text only when DEBUG is on, or the large run slows down.
- [ ] R5 `INCLUDE_COUNTRY_CODES`/`FILTER_COUNTRY_CODES` are a sorted set in Rust. The port keeps input
      order, so logs and `--explain` differ. Sort and remove duplicates. Tests: `country`, `config`.
- [ ] R6 The port makes 6 requests in a redirect loop, Rust makes 5. Match it. Test: `http`, HITS.
- [ ] R7 A space or non-ASCII character in the M3U_URL path or query is percent-encoded by Rust but
      rejected by the port. Encode it. Test: `edge` step 4.
- [ ] R8 (proofs) `parse_walk` and `utf8_walk` are proofs of model functions that the program never
      calls, so the BRIEF's parser and UTF-8 items are not met. Make the shipped parser loop and the
      shipped UTF-8 scan call proved functions, as `chars_start_with` already does. Limit: two
      serious attempts each. If it stays out of reach, keep the tests and list both as UNPROVED.
      The safe-name clause waits on the owner; leave it listed as unproved.

Accepted, do not change: the wording of low-level network errors (connection refused, DNS, timeouts),
https links in redirects failing with the "only http://" error, and the order of parallel Emby calls.

Finish: full suite uncached, then `python3 edge_diff.py` with every scenario except `big`; record both
results here. Only then change the state line to DONE.

## Done (evidence)
- Research + wiki: `wiki/crate-apis.md` (every crate's signatures), HISTORY.md (decisions).
- Crates ported + tested — suite **15/15 targets, 230 tests**, uncached 2026-12-27:
  policy 6, media_url 9, pytext 3, naming 37 (192 parity), config 14 (184 parity),
  playlist 15, paths 9 (12 parity), log 19, fsx 7, httpcommon 10, httpclient 15,
  http 15, emby 16, strm 12, runner 41 (21 pipeline tests), loopprobe 4, app (no tests
  per BRIEF — tests in a binary crate compile but do not run).
- Step 1 runner (commits 33ee80a..8afd9ea): production port + mock-server pipeline tests.
- Step 2 app/main `16ee89b`: flags/exit codes verified on tower (0 for --help/--version/
  --explain, 2 for --bogus/missing M3U_URL/https M3U_URL); USAGE byte-identical (1581 B);
  logger → stdout, matching the oracle.
- Step 3 differential `diff/run_diff.py` + `diff/RESULTS.md` (committed): oracle
  (`cargo build --release --locked`, rust:1-bookworm, v2.2.0) vs bazel app in fresh
  --net=host containers against one static playlist server; scenarios mixed/rich/empty/
  large (50k entries → 33,335 files): **trees byte-identical (sha256), normalised logs
  identical, exit codes identical**. Time+memory recorded: large — rust 20.2 s / 48.2 MB
  vs rattle **13.5 s** / 58.5 MB. `diff/scale.py` = 10k/25k/50k scaling probe.
  En route: found + fixed a real perf bug (see fsx entry + HISTORY "Step 3").
- AnTT proofs (`loopprobe`, default tactic Lemmas.Auto, negative-controlled): next_wait
  bounds, orphan guard (too_many_orphans), parser index walk (`parse_walk` model),
  UTF-8 validator scan (`utf8_walk` model — mirrors http::utf8_prefix + seq_ok, nested-j
  form; a standalone seq_walk core with an unbounded `start` arg is UNPROVABLE: the
  `start + j` overflow goal is false — recorded in HISTORY), and the three production
  cores (chars_start_with, attr_value_range, bytes_contains — called from playlist/pytext).

## Next
The review items above. State outside git lives on the tower: build workspace
`/mnt/cache/rattle/m3u-to-strm` (container `rattle-build`, bazel workdir `/work/m3u-to-strm`),
oracle source `/mnt/cache/rattle/m3u-oracle`, cargo registry volume `m3u-cargo-registry`,
harness + binaries + results in `/mnt/cache/rattle/m3u-to-strm/diff/`.

## Test commands (run on `tower`, inside container `rattle-build`)
- Sync a crate: `cd <repo> && COPYFILE_DISABLE=1 tar cf - rattle/<crate> | ssh tower 'tar
  xf - -C /mnt/cache/rattle/m3u-to-strm --strip-components=1'` (workspace root = contents
  of local `rattle/`; NOTE: `diff/…` paths must sync with plain tar, no strip).
- Suite: `docker exec -w /work/m3u-to-strm rattle-build bash -c "export
  PATH=/root/.cargo/bin:/usr/local/bin:\$PATH; bazel test //... --nocache_test_results"`
  (add `--test_output=all`; count `ok ` lines → 230).
- One crate: `bazel test //fsx:fsx_test --nocache_test_results --test_output=errors`.
- Proofs: `bazel build //loopprobe` (negative control: break a `loop-<var>-measure` in
  `loopprobe/proofs/Invariants.antt` → build must fail → restore; backups in /tmp only —
  `proofs/` allows `.antt` files only).
- Differential: `cd /mnt/cache/rattle/m3u-to-strm/diff && python3 run_diff.py [--large 50000]`
  (needs `diff/bin-rust` + `diff/bin-rattle`; rattle binary: `REAL=$(docker exec rattle-build
  readlink -f /work/m3u-to-strm/bazel-bin/app/app); docker cp rattle-build:$REAL diff/bin-rattle`).
- Naming parity regen: `python3 rattle/naming/tools/gen_parity.py` after naming/fixture edits.

## Rattle notes (hard-won)
- Std has **no `retain`** (HashMap/Vec/BTreeSet) and no `ExitCode`/`print!` macros: use
  `std::io::write(1|2, …)` + `main() -> u8`; rebuild maps/vecs instead of retaining
  (fine at this scale — EXCEPT in per-item hot paths: see fsx).
- `Vec::insert` and `HashMap::remove` DO exist (map.rt:322) — use them in hot paths.
- `ghost` is a reserved keyword (use `missing_dir`); `PathBuf::push` typing → `.join(...)`
  or string concat; no `ok_or`/`ok_or_else` precedent → `match` + early `return Err`;
  no slice `join` → `playlist::join_strings`; `String::replace` only proved for char
  patterns → own `replace_all`; BTreeSet `Iter` yields `&K`; `Mutex::lock()` returns
  Result → `.unwrap()` in tests; `Option<T>` is not Copy — read through match/deref.
- Fresh `Fs` for a second pipeline pass: `fsx::children()` caches listings per directory.
- Process substitution `diff <(…) <(…)` blocked by the local sandbox → scratch python scripts.
- Total-proof gotcha: a `#[total]` core taking an unbounded `usize` argument cannot
  discharge `arg + loop_var` overflow goals (release wrap → wrong-element read, no panic);
  tie the index to a list length via the invariant (nested-loop / `bytes_contains` shape).

## fsx
- Port mirrors `src/fsx.rs` (cache + listings). Cache nuances kept: `remove_file` does
  NOT invalidate on error; `remove_dir_all` DOES invalidate even on failure.
- Perf fix (2026-12-27, HISTORY "Step 3"): `note_created` negative-ancestor branch now
  `children.remove(&parent)` (O(1), the oracle's statement) instead of rebuilding the map;
  `lookup` uses binary search (`sorted_search`, valid: listings are name-sorted, names
  unique per directory); state-2 insert uses `Vec::insert` at the searched position instead
  of push+re-sort. 50k playlist: 286 s → 12.1 s; behaviour re-verified by the differential.

## Not proved / scoped (honest list)
- Sanitize clause ("names never empty / '.' / '..'"): SCOPED — the oracle itself returns
  `safe_filename("..") == ".."`, pinned by parity.json; proving the BRIEF clause would
  break byte-parity. Documented in HISTORY, not silently dropped.
- `utf8_walk` / `parse_walk` are MODEL proofs (index arithmetic), not wired into the shipped
  code (signature mismatch Vec vs slice); shipped guards hold by construction + tests
  (http 15 tests incl. 21 MB streaming download; playlist parser tests).
- `folders_for` / `Stats` skipped (dead code in the oracle, `#[allow(dead_code)]`).