# Handoff status — Rattle port of m3u_to_strm

Last updated: 2026-12-27 ~19:45 tower time. **STATE: DONE — every BRIEF step complete**
(port, all unit/parity/pipeline tests, app/main, differential test, AnTT proofs).
Long record in HISTORY.md; this file stays under 150 lines.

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
None — BRIEF complete. State outside git lives on the tower: build workspace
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