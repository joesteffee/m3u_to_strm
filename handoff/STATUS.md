# m3u-to-strm Rattle port — status

STATE: IN PROGRESS

Last updated: 2026-12-25 — `naming` crate added and green (37/37 tests, including the 192
generated parity fixture cases). Full suite on Tower: `bazel test //...` → "Executed 4 out of
4 tests: 4 tests pass" (policy, media_url, pytext, naming); `bazel run //probe:probe` →
ALL PASS.

**Spec change (2026-12-24, from the owner): deduplication was removed from the Rust source,
now 2.2.0 and merged into this branch. Do not port it or EMBY_NATIVE_PATHS. See BRIEF.md.**

## Where we are

Step 0 research is done and committed (wiki/). The Bazel + Rattle toolchain is validated on
Tower. Four production crates are green on Tower: **`policy`** (the backoff `next_wait` and
orphan-guard `too_many_orphans` arithmetic lifted out of `runner.rs`, with AnTT contracts /
proofs and six unit tests), **`media_url`** (origin rewriting + live-entry handling, nine unit
tests mirroring `src/media_url.rs`), **`pytext`** (Python-compatible `py_trim`,
`py_split_lines`, `contains_ignore_ascii_case`, three unit tests mirroring `src/pytext.rs`),
and **`naming`** (the six naming functions from `src/naming.rs` + a hand-rolled regex-engine
subset, 37 tests including 192 generated parity fixture cases).
This also settled the open dialect question:
`#![dialect(Rust)]` **preserves** `#[total]` proof obligations, and `#[test]` functions can
call the proved functions in the same crate — so proofs and tests coexist in one crate
(no need to split pure/test crates).

Build copy lives at /mnt/cache/rattle/m3u-to-strm (= container /work/m3u-to-strm).
Local authoring copy: /Users/jsteffee/Perplexity/m3u_to_strm/rattle/ (sync with tar over ssh).

## Done

- Research wiki committed (wiki/, 386944f). Toolchain validated on Tower (`bazel build //...`
  green; std theorems check). Runtime API probe PASSED (fs, path, net, time, collections,
  string, env). One API gap: `&str::windows` does not exist — slice by explicit index.
- Studied the sibling port (iptv-proxy) as the structural template. Its test idiom
  (`#[test] fn` + `panic!`/`assert_eq!` in `#![dialect(Rust)]` crates, wired with
  `rattle_test(crate = ":lib")`) is what `policy` follows. Sibling uses no `#[total]` at all.
- **`policy` crate complete and green** (`rattle/policy/`):
  - `next_wait(interval, failures)` — `ensures { (interval ≤ result) × (result ≤ max interval 86400) }`.
    BOTH bounds **PROVED** by `grind` (policy/proofs/Lib.antt). Session 6 restructured the body
    (reviewer's fix) to end with `.max(interval)` after `.min(MAX_BACKOFF_SECONDS)`, which makes
    the lower bound follow from `max` alone — no power lemma needed. Behaviour is unchanged; the
    six tests pin the same values.
  - `too_many_orphans(orphans, total, max_percent)` — full ensures **PROVED** automatically by
    Lemmas.Auto (no hand-written proof needed).
  - Six `#[test]` unit tests pin the exact Rust-oracle values (src/runner.rs): first failures
    wait the plain interval, doubling sequence (120/240/480/960), the 24 h cap, the lower
    bound across the failure range, and the orphan guard's 50-file allowance + percent
    thresholds. All six pass.
  - Header is `#![dialect(Rust)]` + `#![targets("x86_64-linux")]`. BUILD.bazel uses
    `rattle_library` + `rattle_test(crate = ":policy")`, matching the sibling exactly.
- **`media_url` crate complete and green** (`rattle/media_url/`): `rewrite_media_url` (origin
  replacement, path/query/fragment preserved) + `rewrite_live_tv_entry` (keeps the #EXTINF
  line, handles multi-URL live entries). Nine `#[test]` unit tests mirroring `src/media_url.rs`.
  Re-verified green on Tower this session (9 passed, 0 failed). Pure string logic — no
  `#[total]` arithmetic proofs needed here.
- **`pytext` crate complete and green** (`rattle/pytext/`, 2026-12-25): `py_trim` (Python
  `str.strip()` semantics — Unicode whitespace plus the U+001C..U+001F separators),
  `py_split_lines` (Python `str.splitlines()` — all ten line-break code points, CRLF as one
  break, char-boundary-safe so a multi-byte character is never cut), and
  `contains_ignore_ascii_case` (explicit index scan; `&str::windows` has no Rattle equivalent).
  Three `#[test]` unit tests mirror `src/pytext.rs`. Green on Tower (3 passed, 0 failed). The
  dead `strip_prefix` wrapper is intentionally omitted (nothing in `src/` calls it). No
  `#[total]` yet — its termination / no-OOB obligation folds into the playlist-parser proof
  (see "AnTT proofs required" #4).
- **`naming` crate complete and green** (`rattle/naming/`, 2026-12-25): port of the six naming
  functions pinned by `tests/fixtures/parity.json` — `safe_filename`, `parse_movie_name`,
  `parse_series_name`, `extract_season_episode`, `extract_content_id`, `extract_country_code`
  (`should_filter_channel` and `convert_to_emby_path` belong to later crates; the generator
  skips their 184+12 cases). Rattle's std has no regex crate, so the engine subset is
  hand-rolled in-crate: single-pass compiler + backtracking VM with leftmost-first /
  lazy-quantifier semantics (what CPython `re` and the `regex` crate share) — literals, `.`,
  `^`, `$`, classes (`[...]`, `[^...]`, ranges, `\d`, `\s`), groups / non-capturing groups /
  alternation, `* + ? {n} {n,} {n,m}` greedy and lazy, and `(?i)` (ASCII fold; the oracle's
  patterns only rely on ASCII). All **18** oracle patterns are extracted verbatim from
  `src/naming.rs` by `tools/gen_parity.py` (whole-file regex extractor handling both
  single-line and multi-line `static_re!` forms; re-run after any edit to the oracle or the
  fixture corpus — verified idempotent, byte-identical output). The 192 naming fixture cases
  are embedded as generated table-driven asserts. 37 tests green: 10 hand-written engine
  tests, 18 compile-coverage tests (one per oracle pattern), 3 class/escape/anchor regression
  tests, 6 generated parity tests. Two engine bugs found and fixed during the port are now
  pinned by tests: a `Class` VM instruction that never consumed its character (unanchored
  matches silently degenerated to empty matches) and a class-range parser off-by-one that
  dropped `a-b` ranges (`[A-Z]` parsed as three literal chars).
- **`rattle/` committed** to the local `rattle` branch (8e830ce): policy, media_url, probe,
  smoke, and the Bazel/MODULE build config. Public-repo scan clean (no hostnames / credentials;
  only a dummy `?token=x` on reserved `*.example` test domains and `127.0.0.1` loopback in the
  probe). No `._*` / log files present.

## Reviewer note (2026-12-24 18:35) — BOTH ITEMS DONE

The previous run was cut off at 15:36 because the model output fell into a repetition loop.
Nothing was lost, but `rattle/` had never been committed.

1. Commit `rattle/` and this file to the local `rattle` branch now, and commit after every
   crate that turns green. Leave out bazel logs and `._*` files.
   → **DONE (8e830ce).** `rattle/` + STATUS.md committed; secret/hostname scan clean; no
   `._*`/log files. Will commit after each subsequent green crate.
2. The `next_wait` lower bound is provable without any power lemma. End the function with
   `.max(interval)` after the `.min(...)`: the result is the same for every input, because
   factor >= 1 already keeps it at or above the interval, and `interval ≤ result` then
   follows from max alone. Put `(interval ≤ result) × (result ≤ max interval 86400)` in the
   ensures, keep the tests, and update the "UNPROVED" entries and the doc comment.
   → **DONE.** Body restructured to `.min(MAX_BACKOFF_SECONDS).max(interval)`; the ensures is
   now that conjunction; `grind` discharges it (theorem step passes on Tower) and all 6 unit
   tests still pass. The lower bound is PROVED, not merely tested. Doc comment and the
   UNPROVED entries below are updated.

## Resume note (2026-12-25, late)

`naming` is complete and green (37/37) and committed; the Tower build copy is in sync with the
local `rattle/` tree. Next in order: **playlist** (item 2 below). Lessons from the naming port
that apply to playlist: build incrementally and run `bazel test` after each part; keep tool
output narrow (long outputs get pruned); use one small `#[test]` isolation probe per pattern
or feature so a panic names the culprit; Rattle API quirks found so far — `panic!` args are
format strings (`{}` is a specifier), `Inst`-style enum `Save` takes `usize`, `str` methods
like `eq_ignore_ascii_case` take `&char` (not by value like std), bare `-> &str` returns need
`&'static str`.

## Next (in order)

1. ~~naming (sanitize)~~ — DONE and green (37/37, 2026-12-25); see "Done" above. Two
   corrections to this item's old text: the oracle has **18** regexes, not 16 (settled
   mechanically from `src/naming.rs`); and the naming group in parity.json is the 192 cases of
   the six ported functions — `should_filter_channel` (184) and `convert_to_emby_path` (12)
   move with their own later crates. The AnTT obligation is scoped honestly below (the tactics
   cannot reach string/char-class reasoning, and the oracle itself does not satisfy the
   "never \"\" / \".\" / \"..\"" clause).
2. **playlist (M3U parse)** — only 2 simple regexes (tvg-name="...", group-title="..."),
   hand-writable as key="value" extraction. Termination / no-OOB proof via `#[total]`.
3. ~~pytext~~ — DONE and green (3/3, 2026-12-25). `py_trim` / `py_split_lines` /
   `contains_ignore_ascii_case` ported with one unified char scan (no ASCII fast path needed);
   the dead `strip_prefix` is omitted. The `vec![]`+`assert_eq!`-on-`Vec` question is moot: the
   tests check `.len()` plus indexed elements instead (no `vec![]` anywhere). The `#[total]`
   termination / no-OOB proof is deferred — it folds into the playlist-parser proof below
   (`py_split_lines` is that parser's line source).
4. **paths, config** — path joining, env parsing + validation. (media_url is DONE.)
5. **IO crates** (`#![dialect(Rust)]`, unproved like sibling): fsx (atomic write + rename),
   http (hand-rolled HTTP/1.1 over raw TCP, adapt sibling httpclient), emby client, strm, log
   (hand-rolled civil-from-days for the timestamp), runner, app/main.
6. **Differential test**: Rust oracle (rust:1-bookworm, `cargo test --locked` → binary) vs
   Rattle on the same fixtures + a large generated playlist; output trees byte-identical;
   record time + memory for both.
7. Commit locally to `rattle` in small steps. Never push. Never touch main. No credentials or
   private hostnames in files (public repo).

## AnTT proofs required by BRIEF (at minimum)

- next_wait never < interval and never > max(interval, 86400) → BOTH PROVED (grind, session 6).
- orphan guard never permits removal above limit (beyond the 50-file allowance) → PROVED (auto).
- sanitized name: no '/', no NUL, never "" or "." or ".."  → SCOPED HONESTLY, not an AnTT
  target (naming crate, 2026-12-25). The port is string/char-class reasoning over `Vec<char>`
  the tactics cannot reach (same scoping as `media_url`), and the oracle itself does not meet
  the clause as written: `parity.json` pins `safe_filename("..") == ".."` and
  `safe_filename("") == ""`, and the invalid-char class `[\\/:\"*?<>|#]+` does not remove NUL.
  Fidelity to the oracle wins over the BRIEF wording; per the "keep the test, list it as
  unproved" rule the tests stay (generated parity cases + engine tests pin the actual oracle
  behaviour, including the `..` passthrough) and this entry records the clause as
  unproved / unachievable without breaking parity.
- parser + UTF-8 checker terminate, no out-of-bounds indexing  → NOT YET. Scoped precisely:
  "the parser" is `playlist::parse` (src/playlist.rs:47, the M3U entry parser) and "the UTF-8
  checker" is `Utf8Stream` (src/http.rs:213-258, the incremental download validator behind the
  "UTF-8 rejection" contract). `pytext::py_split_lines` is the parser's line source, so its
  totality folds into the playlist proof; the pytext tests are green and pin behaviour meanwhile.

Do not weaken a contract, add an axiom, use `proved = False`, or skip a test to get green.
List unproved items here honestly. IO code is not proved.

## Proved / unproved

- Toolchain + AnTT pipeline: PROVEN working (smoke `max` contract builds; std theorems check).
- Runtime API surface: PROVEN by probe (all groups PASS).
- **policy::next_wait — BOTH bounds PROVED (grind).** Contract is the conjunction
  `(interval ≤ result) × (result ≤ max interval 86400)`. Session 6 restructured the body to
  `.min(MAX_BACKOFF_SECONDS).max(interval)` (reviewer's fix): because the doubling factor is
  ≥ 1 the product is already ≥ interval, so the trailing `.max(interval)` never changes the
  value but makes the lower bound follow from `max` alone — `grind` discharges the conjunction
  with no power lemma. (Previously the lower bound was UNPROVED: grind_qf and grind could not
  evaluate Nat exponentiation `2^n` — "did not look into the power terms" — and
  `Lemmas/Numbers/Elementary/Powers.antt` holds real-power lemmas only. The restructure
  sidesteps that entirely. Behaviour unchanged; 6/6 tests pass.)
- **policy::too_many_orphans (full ensures): PROVED (Lemmas.Auto, no hand proof).**
- policy unit tests: 6/6 pass; media_url unit tests: 9/9 pass; pytext unit tests: 3/3 pass;
  naming unit tests: 37/37 pass (`bazel test //...` → "Executed 4 out of 4 tests: 4 tests
  pass", re-run this session; see Test commands).
- naming: TESTED, not proved — scoping decision recorded under "AnTT proofs required" above
  (string/char-class reasoning is out of AnTT's reach; the oracle pins the behaviour through
  the 192 generated parity cases plus 31 hand-written engine/coverage/regression tests).
- Port-specific proofs (sanitize, parser/UTF-8 termination): NOT YET WRITTEN. pytext is tested
  but not yet `#[total]`; its termination / no-OOB obligation is carried by the playlist-parser
  proof (py_split_lines is that parser's line source). Sibling DESIGN.md:307 warns "Library
  contracts mostly missing → can't prove properties that depend on std internals", and
  DESIGN.md:240-242 calls for "loop invariants for parsers" — so this proof will need hand-written
  loop invariants, not just the auto tactic.

## Regressions

- TLS/https: the sibling HTTP client is http:// only. The production upstream is plain
  http:// so no TLS is needed for parity. Pending decision: whether to reject https URLs at
  startup with a clear error. (Not yet done.)

## Blockers

(none)

## Test commands

- Sync: `cd rattle && tar czf - policy media_url pytext naming | ssh -o BatchMode=yes tower 'tar xzf - -C /mnt/cache/rattle/m3u-to-strm'`
- Full suite: `ssh tower 'docker exec -w /work/m3u-to-strm rattle-build bash -c "export
  PATH=/root/.cargo/bin:/usr/local/bin:\$PATH; bazel test //... --nocache_test_results
  2>&1 | tail -6"'`
  → "Executed 4 out of 4 tests: 4 tests pass" (policy 6, media_url 9, pytext 3, naming 37).
  With `--test_output=all` it also prints `ok <crate>::<test>` per test; the theorem step
  re-proves the next_wait bounds and the orphan guard. naming's per-test log: locate with
  `find /root/.cache/bazel -name test.log -path *naming* | head -1` (the hash path changes
  between workspace resets; hardcoded paths go stale).
- Naming generator (re-run after editing `src/naming.rs` or `tests/fixtures/parity.json`):
  `python3 rattle/naming/tools/gen_parity.py` — extracts all 18 patterns verbatim and all 192
  naming fixture cases into the two marker-delimited generated sections of
  `rattle/naming/src/lib.rt`; idempotent (verified byte-identical re-run).
- `bazel run //probe:probe` → "ALL PASS".