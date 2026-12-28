# Port history (archive)

The full STATUS.md as of 2026-12-26 14:45. Read only a section you need, by heading.

# m3u-to-strm Rattle port — status

STATE: IN PROGRESS

Last updated: 2026-12-26 — **http pure-core port landed** (`rattle/http`, b105391,
5/5 tests green, AnTT contracts + theorem + typing verified on Tower): the
transport-independent half of `src/http.rs` (percent-encoding
`query_string`/`encode_into` — space→`+`, non-ASCII→`%XX` upper-hex — plus
`reason` and the streaming `Utf8Stream` validator). The HTTP engine is vendored
from the sibling port (`rattle/httpcommon` + `rattle/httpclient`, 0367387, both
test targets green, credential scan clean) for the deferred engine-backed
functions (`get_text`/`fetch_to_file`/`io_text`). Full suite now 12/12 targets.
Before that: **reviewer note (2026-12-26 02:40) CLOSED**: the 184
`should_filter_channel` parity cases are now replayed by `rattle/config` — a new
`tools/gen_parity.py` generates a table-driven test from `tests/fixtures/parity.json`
into `config/src/lib.rt` (generated section between markers, like the naming crate);
each case goes through the real env-parsing path (`INCLUDE_COUNTRY_CODES` /
`FILTER_COUNTRY_CODES` joined with ",", `build_in` → `country_rule()` →
`filtered_by_country`), exactly like the oracle's `tests/parity.rs`. Generated output
cross-checked against the fixture by a local script (184/184, 0 mismatches); Tower:
`ok config::parity_should_filter_channel`. Before that: **`log` crate complete and
green (c94e1a1, 19/19)** — full `src/log.rs` port (level mapping,
poison-recovering Mutex capture, `parallel_http_enabled`) plus the timestamp machinery
Rattle std lacks — a bounds-checked TZif parser (RFC 8536 §3.2.2: 6-octet ttinfo
records, verified against the container's real LA file layout) and Hinnant
civil-from-days with floor division. Civil/offset tables cross-checked against Python
datetime (40 rows, incl. negative epochs, leap years, year 9999/10000). Earlier same
day: reviewer note (2026-12-25 18:40) CLOSED — production calls the proved cores
(`playlist::starts_with` → `loopprobe::chars_start_with`, `extract_quoted_attr` →
`attr_value_range`, `pytext::contains_ignore_ascii_case` → `bytes_contains`), `parse_walk`
relabeled MODEL ONLY, suite rerun uncached. Also landed: `config` full port (46aa5db,
13/13) and `paths` (e218934, 9/9 incl. the 12 `convert_to_emby_path` parity cases). Earlier
the same day: the AnTT loop-invariant attempt (index-only cores PROVED in `loopprobe`; see
"Reviewer note (2026-12-25 14:40) — ATTEMPTED"), `naming` (37/37, incl. 192 generated parity
cases), the `config` slice (4/4, later completed to the full port) and `playlist` (13/13).

**Spec change (2026-12-24, from the owner): deduplication was removed from the Rust source,
now 2.2.0 and merged into this branch. Do not port it or EMBY_NATIVE_PATHS. See BRIEF.md.**

## Where we are

Step 0 research is done and committed (wiki/). The Bazel + Rattle toolchain is validated on
Tower. Nine production crates are green on Tower, plus the **http pure core**
(`rattle/http`, 5/5) and the **vendored HTTP engine** (`httpcommon` + `httpclient`,
both green): **`policy`** (the backoff `next_wait` and
orphan-guard `too_many_orphans` arithmetic lifted out of `runner.rs`, with AnTT contracts /
proofs and six unit tests), **`media_url`** (origin rewriting + live-entry handling, nine unit
tests mirroring `src/media_url.rs`), **`pytext`** (Python-compatible `py_trim`,
`py_split_lines`, `contains_ignore_ascii_case`, three unit tests mirroring `src/pytext.rs`),
**`naming`** (the six naming functions from `src/naming.rs` + a hand-rolled regex-engine
subset, 37 tests including 192 generated parity fixture cases), **`config`** (the full
`src/config.rs` port — env parsing, defaults, validation, plus the `CountryRule` +
`filtered_by_country` policy the parser needs, 14 tests incl. the generated 184-case
`should_filter_channel` parity replay),
and **`playlist`** (the M3U entry parser from `src/playlist.rs`, 13 tests), **`paths`**
(container→Emby path mapping from `src/paths.rs`, 9 tests incl. the 12 `convert_to_emby_path`
parity cases), **`log`** (the full `src/log.rs` port + TZif/POSIX-TZ timestamp machinery,
19 tests), and **`fsx`** (the full `src/fsx.rs` port — cached filesystem view, atomic
`.part` writes + rename, subtree repair, 7 tests — see "Done" below).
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
  thin `strip_prefix` wrapper (over `str::strip_prefix`) is kept — the `paths` crate uses it
  for the container-prefix test. No
  `#[total]` in-crate yet — `contains_ignore_ascii_case`'s index-only core is proved in
  `loopprobe` as `bytes_contains` (2026-12-25, see "AnTT proofs required" #4); `py_trim` /
  `py_split_lines` keep the char-boundary scoping.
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
- **`naming` committed** (fc9ac0a) — see the bullet above for the full record.
- **`config` slice + `playlist` crates complete and green** (`rattle/config/`,
  `rattle/playlist/`, 2026-12-25): `config` carries the minimal `src/config.rs` slice the
  parser needs — `CountryRule` (Off/Include/Exclude; the oracle's `Default` = `Off` is built
  explicitly since Rattle derives are unverified) + `filtered_by_country` (let-else rewritten
  as a match). `playlist` ports `src/playlist.rs`: `Item`/`Playlist`/`is_empty`, `parse`
  (URL-path classification, `tvg-name` py_trim + empty-skip, country filtering of live TV,
  verbatim live entries), `movie_target`/`series_target` (delegating to `naming`). The two
  oracle regexes are hand-rolled as `extract_quoted_attr`, mirroring the regex crate's
  leftmost-first `captures()` semantics (empty run or unterminated value does not match; the
  scan resumes one char later so a later occurrence can win) — covered by direct unit tests.
  Logging is omitted (no log crate yet), so the log-only `truncate`/`log_summary` and the
  log-only `group_title` computation are not ported; `starts_with` is a hand-rolled char
  compare (no unverified std method assumed). 13 tests green: ports of all nine oracle
  `#[test]` fns (if/panic style, no assert_eq! needed) + extractor/trim/whitespace/is_empty
  coverage. Both crates built green on the first Tower build — Rattle's Rust dialect accepted
  impl blocks, match-on-ref, tuple destructuring, `continue` inside a match arm, and
  `is_some()` without changes.
- **`paths` crate complete and green** (`rattle/paths/`, 2026-12-25): port of `src/paths.rs`
  — `emby_path` (the oracle's `Config::emby_path` as a free function: the three
  (container, Emby) mappings tried in order, first plain-string prefix match wins, unset Emby
  dirs skipped, directory-itself → bare Emby dir, no match → unchanged) + `join_posix`
  (pathlib-style normalisation: empty/`.` segments dropped, `//` root preserved for live
  mounts, segment-less base → just the relative). The `&Path` → string step
  (`to_string_lossy`) stays at the IO boundary; everything works on `&str`. Empty-string Emby
  dirs never reach `emby_path` (the harness's `codes()` and config's `text()` both filter
  "" → None); the parity test replays that coercion so all 12 `convert_to_emby_path` fixture
  cases are reproduced literally, including the `movies_extra` compatibility quirk
  (`/usr/src/app/movies_extra/x.strm` → `/mnt/media/Movies/_extra/x.strm`). 9 tests green:
  the oracle's own 8 unit tests + the 12-case parity replay. Negative control: removing
  `trim_start_slashes` fails 6 tests incl. parity (the 3 that still pass are exactly the
  trim-independent ones); restored → green. Full suite 7/7. No `#[total]` — the functions
  build `String`s (naming/media_url scoping); the index-scan technique is proved in
  `loopprobe`. Committed e218934.
- **`config` full port complete and green** (`rattle/config/`, 46aa5db, 2026-12-25): completes
  the slice above into the full `src/config.rs` port — `Config` struct + `default_config`,
  `config_keys` env table, `build_in(env)` pure seam (`build()`/`env_from_process()` stay the
  real-process IO boundary, unproved), all env keys/defaults/validation, `CountryRule` +
  `filtered_by_country` policy, hand-rolled ASCII case (`upper_ascii`) instead of unverified
  std `to_uppercase`, unsigned fields parsed via `i64` rejecting negatives, country codes
  deduped into `Vec<String>` (no BTreeSet→Vec conversion proved), error messages with
  hand-rolled quotes instead of `{:?}`. 13 tests green (the oracle's 8 unit tests as
  field-comparison ports — Rattle `PartialEq`/`Default` derives unverified here — plus
  build/parse coverage). Negative control: removing the `parse_text` empty-filter fails
  exactly `media_url_base` and `playlist_read_timeout`; restored → suite 7/7.
  2026-12-26 addendum (reviewer note 02:40 CLOSED): +1 generated test —
  `parity_should_filter_channel`, 184 table-driven cases from `tests/fixtures/parity.json`
  replayed through the real env path (`sfc_case`: lists joined with ",", `build_in` →
  `country_rule()` → `filtered_by_country`), generated by `rattle/config/tools/gen_parity.py`
  into the marked section of `lib.rt`; `ok` on Tower (crate now 14/14).
- **`log` crate complete and green** (`rattle/log/`, c94e1a1, 2026-12-26): full port of
  `src/log.rs` — `Level` (Debug=10/Info=20/Warning=30/Error=40) with exact label mapping
  (`label_for_value` single source of truth; only 10/30/40 map to a label, everything
  else → "INFO"), min-level gate, `init_from_env` (`LOG_LEVEL`: DEBUG / WARNING|WARN /
  ERROR, else Info), one-lock `emit` with the stdout sink + capture sink, `Capture`
  lifecycle (`start` raises to Debug and returns the previous level; `lines`/`lines_at`
  case-sensitive `" - LABEL - "` filter; end/Drop restores the previous level),
  `set_level`, `parallel_http_enabled` (`M3U_PARALLEL_HTTP` unset or ≠ "0" → true, "0" →
  false). Rattle-specific adaptations, all pinned by tests: `Mutex::lock()` returns
  `Result<MutexGuard, PoisonError>` here, so every lock site uses the oracle's
  poison-recovery pattern; enums are not `Copy`, so `Level` is never used after a move;
  `io::write_all` for the sink writes. Timestamps: Rattle std has **no timezone support**,
  so `chrono::Local`'s `%Y-%m-%d %H:%M:%S` is reproduced by (a) a bounds-checked TZif
  parser — RFC 8536 §3.2.2 6-octet ttinfo records (utoff i32 BE + isdst u8 + desig_idx
  u8), v1→v2 fallback, transition binary search — (b) a POSIX-TZ offset parser with
  glibc's compact `hhmm[ss]` form ("XXX-1234" = 12:34 west), and (c) Hinnant
  civil-from-days with floor division for negative epochs + chrono-style never-truncating
  padding (year 10000 renders as "10000"). 19 tests: civil + offset reference tables
  (40 rows) cross-checked against Python datetime, leap-day and year-9999/10000
  boundaries, TZif v1/v2 fixtures + v1 fallback + malformed/magic/truncated inputs, live
  `/usr/share/zoneinfo` resolution (DST edges of 2026; skipped gracefully when the file
  is absent), POSIX offsets (13 cases), level mapping, capture lifecycle, exact line
  shape, exact-contains tag filter. Debugging record: the first fixture round failed 5
  tests — the port's parser was RIGHT (6-octet records per RFC 8536, confirmed against
  the container's real LA file hexdump); the hand-built fixtures were wrong (7-octet
  records), one hand-written reference row was wrong (951955199 = 2000-03-01 23:59:59,
  not 00:00:00 — Python-datetime-verified), and one tag-filter test used a line carrying
  both tags. All fixed; suite 8/8 green, EXIT=0.
- **`fsx` crate complete and green** (`rattle/fsx/`, e74cb75, 2026-12-26): full port of
  `src/fsx.rs` v2.2.0 — the cached filesystem view for the STRM pipeline. `Fs` keeps two
  caches (`children: HashMap<PathBuf, Option<Children>>`, `contents: HashMap<PathBuf,
  Option<String>>`, negative caching via `None`) + a `reads` counter; `write_file` does an
  atomic `<path>.m3u-to-strm.part` write with parent creation (`create_dir_all`) then
  `rename`; `note_created` refreshes existing cache entries only (no seeding) and does
  `children.remove(parent)`; `forget_subtree` drops a dir's cached subtree; stale-missing
  repair re-lists when a cached dir vanishes; `walk_strm`/`has_strm_under` walk `.strm`
  files. 7 tests: the oracle's four (parent-dir creation, readdir+read caching, dir-create
  repairs a cached missing parent, unreadable dir looks empty not panic) + three
  pure-helper tests (`name_lt`, `sorted_by_name`, `has_suffix`). Three documented
  deviations (header): `reads` is plain `usize` not `AtomicUsize`; `HashMap::retain`
  replaced by an equivalent rebuild; listing sorts use a hand-rolled stable merge sort
  (`sorted_by_name`) to avoid the `Sort` trait's `sort_by` AnTT comparator contract.
  Rattle lessons that unblocked the build: (1) the crate attrs
  `#![targets("x86_64-linux")]` + `#![dialect(Rust)]` are MANDATORY — without them the
  default dialect demands AnTT loop proofs ("has goals that proofs/ doesn't answer") and
  enforces IO confinement ("may do any IO ... mark the function `#[unconfined]`"); the
  Rust dialect auto-discharges obvious index loops and permits IO without `#[unconfined]`,
  consistent with config/playlist/paths. (2) Rattle structs are LINEAR by default — a value
  dropped at a return/scope point without `Drop` is a compile error; fixed with
  `#[derive(Drop)]` on `Entry` + `Fs` (core idiom, `library/core/src/str/parts.rt`). (3)
  `RefPath` (from `.parent()`/`.file_name()`) has no `as_path` — pass it directly to
  `AsPath`-taking fns (`fs::create_dir_all(parent)`). 7/7 green; suite 9/9 EXIT=0.
- **HTTP engine vendored** (`rattle/httpcommon/`, `rattle/httpclient/`, 0367387,
  2026-12-26): the sibling port's HTTP engine copied verbatim (same `@rattle`
  toolchain via `local_path_override`; the sibling builds with the identical
  toolchain). `httpcommon` is std-only (`Url` + range helpers); `httpclient` builds
  on it (`get`/`fetch_once`/`open_stream`/`pipe_to` + mock-server tests). Both test
  targets green on Tower uncached (`//httpcommon:httpcommon_test` +
  `//httpclient:httpclient_test`, exit 0, both ok). Credential scan clean — the only
  host-like hits are `listener.local_addr()` method calls in tests that bind
  `127.0.0.1:0` mock servers. Not modified.
- **`http` crate pure core complete and green** (`rattle/http/`, b105391, 2026-12-26):
  the transport-independent half of `src/http.rs` — `query_string`/`encode_into`
  (percent-encoding: unreserved left alone, space → `+`, every other byte → `%XX`
  upper-hex, so `é` → `%C3%A9`), `reason` (status → reason phrase), and the
  streaming `Utf8Stream` validator (`push`/`finish`, error at the offending byte).
  5/5 tests green on the first build, AnTT "Checking the contracts / theorem /
  typing" verified for `//http:http`. **Documented deviation:** `Utf8Stream` uses a
  hand-rolled `utf8_prefix` scanner instead of the oracle's `core::str::from_utf8` +
  `Utf8Error::valid_up_to`/`error_len` (those accessors exist in the Rattle std, but
  no user crate here has been shown to reach `core::str` items from a
  `rattle_library`); it reproduces the oracle's observable behaviour exactly (a char
  split across reads is buffered; a mid-char or invalid byte errors at the right
  position). **Deferred** to the engine-backed milestone (needs `//httpclient` + a
  mock-server harness + a temp-dir helper): `get_text`, `fetch_to_file`, `io_text`,
  `agent`, `error_text`, `status_of`.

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

## Resume note (2026-12-26, latest)

`http` pure core (b105391, 5/5) + the vendored engine (`httpcommon` + `httpclient`,
0367387) are done — suite 12/12 uncached (EXIT=0), Tower in sync. Next in order: the
engine-backed half of http (`get_text`/`fetch_to_file`/`io_text` over the vendored
`//httpclient`, with mock-server tests), then emby client, strm, runner, app/main. BRIEF risk #1
(`read_dir`) is RESOLVED — signature read off Tower 2026-12-25: `fs/directory.rt:40`
`pub fn read_dir<P: AsPath + Drop>(path: P) -> io::Result<ReadDir>`; `ReadDir` is an
`Iterator<Item = io::Result<DirEntry>>` over a 4096-byte `getdents64` buffer (lazy — fine
for 225k-entry dirs); `DirEntry::{file_name, path, metadata, file_type}` +
`DirEntryExt::ino`; contract-backed `Logged::read_entries` exists (`fs/logged.rt:161`) if
AnTT claims over listing are ever needed. `//probe:probe` already uses it and ran
ALL PASS. See wiki/risks-and-approaches.md. Lessons that carry
forward: build incrementally and run `bazel test` after each part; keep tool output narrow
(long outputs get pruned); use one small `#[test]` isolation probe per pattern or feature so a
panic names the culprit; port the oracle's own unit tests first as the behavioural net. Rattle
API quirks found so far — `panic!` args are format strings (`{}` is a specifier), `Inst`-style
enum `Save` takes `usize`, `str` methods like `eq_ignore_ascii_case` take `&char` (not by value
like std), bare `-> &str` returns need `&'static str`. Confirmed working without changes in
the playlist port: impl blocks with `&self` methods, match on `&enum` with payload binding,
tuple destructuring, `continue` inside a match arm, `is_some()`, `String::push(char)`,
`vec![]`, struct-literal field inits, `format!` with positional args and escaped quotes.
Tower gotcha: multiple bazel output bases live under /root/.cache/bazel (other projects are
built there too) — when locating a test.log, match the crate's target dir (e.g. `*config_test*`)
AND check the test names inside, or you may read a sibling project's log (hit this with a
24-test `config::defaults_without_env` log that was not ours).

## Reviewer note (2026-12-25 14:40)

Rerun on Tower: 6/6 targets, 72 tests pass, sources match the commit. Good work.

**The parser and scan-loop proofs are still open, not "out of reach".** The log shows no
`#[total]`, invariant or measure was ever tried outside `policy`, so "the tactics cannot reach
it" is an assumption. Termination and bounds need only index arithmetic (`i < len`, `len - i`
gets smaller), not reasoning about string contents. wiki/antt-contracts.md already describes the
route: loop invariants and measures in `proofs/Invariants.antt`. The Rattle source has many
examples: `find /mnt/cache/rattle/src/rattle -name Invariants.antt`.

Do this before `paths`, with a limit of about 2 hours in total:
1. Read two or three short Invariants.antt files that belong to a `while i < v.len()` loop.
2. Try the smallest loop first: `starts_with` in playlist (takes `Vec<char>`), as a `#[total]`
   function. Move index-only helpers that take slices into their own functions if that helps.
3. If it works, do `extract_quoted_attr`, the line loop in `parse`, and the pytext loops.
4. If it fails, write down the exact code tried and the exact error in this file, change the
   wording to "tried, failed because ...", and go on with `paths`.
Never claim something is unprovable without an attempt on record.

`safe_filename("..")`: keep matching the Rust version for now; the owner has been asked.

After a milestone, just continue with the next item. End the run only when all is DONE or
BLOCKED.

## Reviewer note (2026-12-25 14:40) — ATTEMPTED: loop proofs SUCCEEDED (2026-12-25 ~16:45)

The claim "the AnTT tactics cannot reach the parser/scan loops" was an assumption and is now
**disproved for the index-only loops**. Attempt on record, exactly as asked:

**What was built.** A separate scratch crate `rattle/loopprobe/` (kept out of the green
`playlist` crate so a broken experiment could never regress the 72-test suite). It holds the
index-only cores of the four loops, each `#[total]`, with `loop-<var>` invariants and
decreasing measures in `loopprobe/proofs/Invariants.antt` (shape copied from
`tests/programs/vec/app` and `tests/programs/counter`; default tactic `Lemmas.Auto` only —
**no hand-written `grind_qf` answers were needed anywhere**):

- `chars_start_with(lc: Vec<char>, pc: Vec<char>) -> bool` — the index-only core of
  `playlist::starts_with` (the early `return false` rewritten as an `ok` seed, single exit).
  Invariant `i ≤ length pc × i ≤ length lc`, measure `length pc - i`.
- `attr_value_range(cs: Vec<char>, needle: Vec<char>) -> Option<(usize, usize)>` — the three
  nested search loops of `playlist::extract_quoted_attr` (returns the capture range instead
  of building a `String`, to avoid the String hidden-part problem). Invariants
  `start ≤ length cs + 1`, `j ≤ length needle`, `k ≤ length cs`; measures
  `length cs + 1 - start`, `length needle - j`, `length cs - k`.
- `bytes_contains(hay: Vec<u8>, needle: Vec<u8>) -> bool` (+ helpers `ascii_lower`,
  `byte_case_eq`) — the two nested loops of `pytext::contains_ignore_ascii_case`. Same
  invariant/measure pair as `attr_value_range` (`i ≤ length hay + 1`, `j ≤ length needle`).
- `parse_walk(lines: Vec<bool>) -> usize` — a faithful index-walk skeleton of the `parse`
  line loop (same guard `index < lines.len()`, same +1/+2 step, same guarded double read;
  `parse`'s `continue` restructured to `if/else`). Invariant `index ≤ length lines + 1`,
  measure `length lines + 1 - index`. **MODEL ONLY** (relabelled per reviewer note
  2026-12-25 18:40 item 2): it proves this skeleton in isolation; production does not call
  it and it is not a proof of the real `parse` loop.

**The exact first failure and its diagnosis (the "attempt on record" the note asked for).**
The first build of `attr_value_range` failed with:

```
goal loop-start-preserved, line 47 : attr_value_range.loop-start { ... }
goal loop-start-smaller,  line 47 : (attr_value_range.loop-start-measure { ... })
                                      < (attr_value_range.loop-start-measure { ... })
found 1 error
```

This was a **false invariant, not a missing tactic**: `start ≤ length cs` is *false* when the
needle is empty, because the generalized probe admits `needle.len() = 0` and with `n = 0` the
guard `start + n <= cs.len()` still lets the last iteration push `start` to `cs.len() + 1`.
(The real `extract_quoted_attr` always builds a needle of length ≥ 2 — `=` plus two quotes —
but the probe was deliberately generalized.) Fixed by shifting the bound and measure by 1
(`length cs + 1`), **not** by adding a `requires { needle.len() ≥ 2 }` precondition — the
house rule forbids strengthening a `requires` to get a pass, and the `+1` version is true for
every `n` including 0. Out-of-bounds safety does not depend on this invariant at all: it
follows from the loop guard (`j < n` and `start + n ≤ cs.len()` give `start + j < cs.len()`).
After the fix the build went green with the default tactic closing every nested-loop goal.

**Negative controls (a green build alone does not show the proof was checked).** Each measure
was deliberately broken (`λ now. length … - now.<var>` → `λ now. now.<var>`, an *increasing*
measure) and the build was confirmed to FAIL on the corresponding goal, then restored:

- `chars_start_with`: `loop-i-measure = λ now. now.i` → build fails on `goal loop-i-smaller`.
- `attr_value_range`: `loop-start-measure = λ now. now.start` → fails on `loop-start-smaller`.
- `bytes_contains`: `loop-i-measure = λ now. now.i` → fails on `goal loop-i-smaller` (exact
  error: "`bytes_contains` has goals that its tactic doesn't prove … goal loop-i-smaller,
  line 97").
- `parse_walk`: `loop-index-measure = λ now. now.index` → fails on `goal loop-index-smaller`.

All four restored → `bazel build //loopprobe` green again. So the termination + no-out-of-bounds
discharge is real, not vacuous.

**What is still open (honest scoping).** The *full* functions are not `#[total]` and are not
proved: the `String`/`Vec` building around each core (needle construction, capture output,
playlist assembly) and the `&str`→`chars()`/`as_bytes()` conversions are not spec'd by AnTT,
and `py_trim`/`py_split_lines` still walk by `char` with char-boundary slicing (the
`media_url` precedent). So the reworded claim is: **"the index-only loops are proved
(termination + no-OOB, default tactic, negative-controlled); the String/Vec building around
them is not spec'd by AnTT."** The old wording "the tactics cannot reach it" was wrong for the
index arithmetic and has been corrected in `rattle/playlist/src/lib.rt` and
`rattle/pytext/src/lib.rt` doc comments.

**Suite impact:** none. `bazel test //...` re-run after the change → "Executed 6 out of 6
tests: 6 tests pass"; `loopprobe` is a library with no tests, built green.

**Follow-up: DONE (2026-12-25 late).** The proved cores are now called by production —
`playlist`/`pytext` depend on `//loopprobe` and delegate to `chars_start_with`,
`attr_value_range` and `bytes_contains` (the shared-crate option, so `loopprobe` stays the
proof record rather than a scratch crate). `parse_walk` is relabelled model-only. See
"Reviewer note (2026-12-25 18:40) — CLOSED" below.

## Reviewer note (2026-12-25 18:40) — CLOSED (2026-12-25 late)

The loop proofs are good work, but they cover copies in `loopprobe` that production never calls,
so they guarantee nothing about the shipped code. After the current `config` work, before the
end-to-end tests:
1. Make production call the proved cores: `playlist::starts_with` -> `chars_start_with`,
   `extract_quoted_attr` -> `attr_value_range`, `pytext::contains_ignore_ascii_case` ->
   `bytes_contains`. Move the cores into the crates that use them, or depend on one shared crate.
2. `parse_walk` is only a model of the `parse` loop. Either drive the real loop from a proved
   step function, or list it as "model only, not proved for `parse`".
3. Rerun all tests. Until this is done, do not describe these production functions as proved.

**Resolutions:**

1. **DONE — production calls the proved cores.** Chose the "depend on one shared crate" option:
   `playlist` and `pytext` now depend on `//loopprobe` and delegate to it. `playlist::starts_with`
   collects `Vec<char>` then calls `loopprobe::chars_start_with`; `playlist::extract_quoted_attr`
   delegates its three search loops to `loopprobe::attr_value_range` (returns the `[start,end)`
   capture range; only the `String`-building stays in the wrapper); `pytext::contains_ignore_ascii_case`
   converts to bytes and calls `loopprobe::bytes_contains`. The `&str`→`Vec<char>`/`Vec<u8>`
   conversions stay in the wrappers, outside the proved cores. `loopprobe` remains the proof record
   (invariants + measures + negative controls); it is no longer a scratch crate production ignores.

2. **DONE — `parse_walk` relabeled "model only, not proved for `parse`".** Chose the second option
   (list it), not the first (drive the real loop from a proved step function). Reason: the real
   `parse` loop builds `String`/`Vec` and calls unspecced helpers, so it cannot be `#[total]`; a
   loop-free "step function" would only prove trivial index arithmetic (`index+1`/`index+2`) while
   the shipped `while` loop itself stayed AnTT-unchecked — coverage in name only. `parse`'s
   termination/no-OOB therefore remain held by construction (monotonic `index`, guarded reads) +
   the 13 playlist tests, and are NOT described as proved. The relabel is in the `loopprobe`
   `parse_walk` doc comment and the `playlist` proof-scoping doc comment.

3. **DONE — full suite rerun uncached on Tower** after the rewiring: `bazel test //...
   --nocache_test_results` → "Executed 7 out of 7 tests: 7 tests pass", EXIT=0 (policy, media_url,
   pytext, naming, config, playlist, paths). Production functions are described as proved ONLY
   where production actually calls a proved core; `parse` itself is not.

## Next (in order)

1. ~~naming (sanitize)~~ — DONE and green (37/37, 2026-12-25); see "Done" above. Two
   corrections to this item's old text: the oracle has **18** regexes, not 16 (settled
   mechanically from `src/naming.rs`); and the naming group in parity.json is the 192 cases of
   the six ported functions — `should_filter_channel` (184) and `convert_to_emby_path` (12)
   move with their own later crates. The AnTT obligation is scoped honestly below (the tactics
   cannot reach string/char-class reasoning, and the oracle itself does not satisfy the
   "never \"\" / \".\" / \"..\"" clause).
2. ~~playlist (M3U parse)~~ — DONE and green (13/13, 2026-12-25); see "Done" above. The two
   regexes were hand-rolled as `extract_quoted_attr` per this item's plan. The `#[total]`
   termination / no-OOB proof was originally NOT attached here ("the tactics cannot reach" —
   reworded 2026-12-25 after the loopprobe attempt: the index-only cores ARE proved, see
   "Reviewer note (2026-12-25 14:40) — ATTEMPTED"); termination/no-OOB for the full functions
   hold by construction (index strictly increases, bounded by `lines.len()`; every access
   guarded) and are pinned by the 13 tests. Recorded under "AnTT proofs required" below.
3. ~~pytext~~ — DONE and green (3/3, 2026-12-25). `py_trim` / `py_split_lines` /
   `contains_ignore_ascii_case` ported with one unified char scan (no ASCII fast path needed);
   the dead `strip_prefix` is omitted. The `vec![]`+`assert_eq!`-on-`Vec` question is moot: the
   tests check `.len()` plus indexed elements instead (no `vec![]` anywhere). The `#[total]`
   termination / no-OOB proof: `contains_ignore_ascii_case`'s index-only core is now PROVED
   (`loopprobe::bytes_contains`, 2026-12-25); `py_trim`/`py_split_lines` keep the char-boundary
   scoping (see "AnTT proofs required" and the pytext doc comment).
4. ~~paths~~ — DONE and green (9/9 incl. the 12 `convert_to_emby_path` parity cases,
   2026-12-25, e218934); see "Done" above. ~~config (rest)~~ — DONE and green (full
   `src/config.rs` port: env parsing, defaults, validation; 13/13, 46aa5db); see "Done" above.
   (media_url is DONE.)
   ~~**Still missing (reviewer, 2026-12-26 02:40):** no Rattle test replays the 184
   `should_filter_channel` cases in parity.json.~~ DONE 2026-12-26: `rattle/config/tools/gen_parity.py`
   generates a table-driven `parity_should_filter_channel` test into `config/src/lib.rt` (generated
   section between markers, naming-crate idiom); every case goes through the real env-parsing path
   (`sfc_case`: the two lists joined with ",", `build_in` → `country_rule()` → `filtered_by_country`),
   exactly like the oracle's `tests/parity.rs`. Generated output cross-checked against the fixture
   locally (184/184 parsed, 0 mismatches); Tower: `ok config::parity_should_filter_channel` inside a
   PASSED `//config:config_test`.
5. **IO crates** (`#![dialect(Rust)]`, unproved like sibling): ~~log~~ DONE (c94e1a1,
   19/19 — hand-rolled TZif + civil-from-days timestamp machinery, see "Done"), ~~fsx~~
   DONE (e74cb75, 7/7 — cached fs view, atomic write + rename, see "Done"), http
   PURE CORE DONE (b105391, 5/5 — percent-encoding + reason + Utf8Stream, see "Done")
   with the engine vendored (0367387); STILL OPEN: the engine-backed http
   (`get_text`/`fetch_to_file`/`io_text` over `//httpclient` + mock-server tests),
   then emby client, strm, runner, app/main.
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
- parser + UTF-8 checker terminate, no out-of-bounds indexing → INDEX-ONLY CORES PROVED
  (2026-12-25, `loopprobe` crate) and three of them now CALLED BY PRODUCTION (rewired per
  reviewer note 2026-12-25 18:40); full functions still scoped honestly. "The parser" is
  `playlist::parse` (src/playlist.rs:47) — ported (`rattle/playlist/`, 13/13 tests). The
  reviewer's 2026-12-25 14:40 note asked us to try loop invariants before writing the parser
  off as "out of reach"; we did (full record + exact first error + four negative controls under
  "Reviewer note (2026-12-25 14:40) — ATTEMPTED"). Result: the **index-only** loops are
  `#[total]` and PROVED in `rattle/loopprobe/` — `chars_start_with` (called by starts_with),
  `attr_value_range` (called by extract_quoted_attr's three nested loops), `bytes_contains`
  (called by contains_ignore_ascii_case) — each with `loop-<var>` invariants + decreasing
  measures, discharged by the default tactic, and each negative-controlled (breaking a measure
  fails the build on its `-smaller` goal). `parse_walk` (parse's line-loop index walk) is a
  MODEL ONLY: it proves the skeleton in isolation, but production does not call it and the real
  `parse` loop is not `#[total]` (it builds `String`/`Vec` and calls unspecced helpers), so it
  is not proved — see reviewer note 2026-12-25 18:40 item 2. What is still NOT proved is the
  `String`/`Vec` building around the cores and the `&str`→char/byte conversions (AnTT does not
  spec them), and `py_trim`/`py_split_lines` still walk by `char` with char-boundary slicing
  (the `media_url` precedent). So termination/no-OOB for the full `parse` hold by construction
  (monotonic `index`, guarded reads) + the proved index arithmetic + the 13 tests; the old
  "the tactics cannot reach it" wording was wrong for the index arithmetic and is corrected in
  the playlist/pytext doc comments. "The UTF-8 checker" (`Utf8Stream`, src/http.rs:213-258) is now PORTED
  (`rattle/http`, b105391) — TESTED (5/5), not `#[total]`-proved; it validates with a
  hand-rolled `utf8_prefix` byte scanner (see "Done"). The engine-backed http
  functions remain open (item 5).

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
  naming unit tests: 37/37 pass; config: 14/14 (13 unit + the generated 184-case
  `parity_should_filter_channel` replay); playlist: 13/13; paths: 9/9; log: 19/19;
  fsx: 7/7 (4 ported oracle tests + 3 pure-helper tests); http: 5/5 (pure core, b105391);
  `bazel test //...` → "Executed 12 out of 12 tests: 12 tests pass", rerun uncached after
  the http crate + vendored engine; see Test commands.
- naming/config/playlist: TESTED, not proved as whole functions — scoping decisions recorded
  under "AnTT proofs required" above (the oracle pins the behaviour through the 192 generated
  parity cases plus hand-written engine/coverage/regression and parser tests). NOTE: the
  "string/char-class reasoning is out of AnTT's reach" wording was correct for `naming`
  (regex/char-class matching) and `media_url` (char-boundary slicing), but was WRONG for the
  index-only loops — see the loopprobe entry below.
- **paths: TESTED, not proved** (2026-12-25) — like naming/media_url, `emby_path`/`join_posix`
  build `String`s, which AnTT does not spec; the only loop (`trim_start_slashes`) is an
  index-only scan whose technique is proved in `loopprobe`. Behaviour pinned by the oracle's
  8 unit tests + the 12 parity cases, with a negative control (removing `trim_start_slashes`
  fails 6 tests incl. parity → restored → green).
- **loopprobe index-only loop cores: PROVED (2026-12-25); three now called by production.**
  `chars_start_with`, `attr_value_range`, `bytes_contains`, `parse_walk` are `#[total]` with
  hand-stated `loop-<var>` invariants + decreasing measures; the default tactic (Lemmas.Auto)
  discharges every goal (no hand-written `grind_qf` answers), and each measure was
  negative-controlled (broken measure → build fails on the `-smaller` goal → restored → green).
  Per reviewer note (2026-12-25 18:40), `playlist`/`pytext` now depend on `//loopprobe` and
  delegate to the first three, so those proofs cover shipped code (the `&str`→char/byte
  conversions and `String`-building stay in the wrappers, outside the cores). `parse_walk` is
  MODEL ONLY — not proved for `parse`, not called by production. Full record, the exact
  first-failure error and the `+1`-invariant diagnosis are under "Reviewer note (2026-12-25
  14:40) — ATTEMPTED". Still open: the `String`/`Vec` building around the cores, the `&str`
  conversions, and `py_trim`/`py_split_lines` char-boundary slicing. `Utf8Stream` is now
  ported + tested (`rattle/http`, b105391) but not `#[total]`-proved (hand-rolled byte scanner).
- **log: TESTED, not proved** (c94e1a1, 2026-12-26) — IO-bearing (Mutex, stdout sink,
  zoneinfo file read) and `String`-building, like naming/media_url/paths; the civil-time
  arithmetic (floor division, Hinnant civil-from-days, TZif binary search) is pure but not
  `#[total]`. Behaviour pinned by 19 tests incl. a 40-row civil/offset reference table
  cross-checked against Python datetime, TZif fixtures verified against RFC 8536 §3.2.2 and
  the container's real LA file layout, and live-zone resolution. No proved-core dependency
  (deliberately does NOT use loopprobe::bytes_contains for the case-SENSITIVE tag filter).
- Port-specific proofs (sanitize, parser/UTF-8 termination): sanitize SCOPED HONESTLY (the
  clause is unachievable without breaking parity — `safe_filename("..") == ".."` is pinned by
  parity.json); parser termination/no-OOB now has its index arithmetic PROVED (loopprobe) with
  the rest held by construction + 13 tests; Utf8Stream is ported + tested (b105391), not proved.
  Sibling
  DESIGN.md:307 warns "Library contracts mostly missing → can't prove properties that depend
  on std internals" — that still applies to the String/Vec building, but NOT to the index
  arithmetic, which hand-written loop invariants do reach (proven this session).

## Regressions

- TLS/https: the vendored HTTP engine (`//httpclient`) is http:// only — its `prepare()`
  rejects https with "only http:// upstreams are supported (TLS is not implemented)". The
  oracle's `src/http.rs` uses ureq, which DOES support https, so this is a real regression
  against the oracle. The production upstream is plain http:// (no TLS needed for parity),
  but per the BRIEF the engine-backed http functions must reject https URLs at startup with
  a clear error and never fall back silently. NOT YET WIRED: the engine-backed http
  functions (`get_text`/`fetch_to_file`/`io_text`) are deferred, so the https-rejection path
  is not yet in shipped code. Tracked as the first task of the engine-backed http milestone.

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

## Step 3 — differential test (2026-12-27, ~19:30 tower) + a real perf bug found and fixed

Harness: `diff/run_diff.py` (tower copy at `/mnt/cache/rattle/m3u-to-strm/diff/`). Oracle built
with `cargo build --release --locked` in `rust:1-bookworm` (registry cached in volume
`m3u-cargo-registry`); Rattle binary extracted from `bazel-bin/app/app`. Both run in fresh
`--net=host` containers against one static playlist server (`http.server` subclass), env
`M3U_URL/INTERVAL_SECONDS=0/LOG_LEVEL=INFO/M3U_CACHE_HOURS=0`, output tree mounted fresh at
`/usr/src/app` (the fixed location — there is no env override for it; that cost one debugging
cycle: first run produced empty trees). Compare: sorted relative paths + sha256 per file,
normalised logs (timestamps→TS, out-dir→OUT, server→SRV), exit codes. Time = binary wall time
in-container; peak RSS = `VmHWM` sampled from `/proc` (0 = outlived no sample).
Scenarios: mixed (3 files), rich (13), empty (0), large (`--large 50000` → 33,335 files).
Result (`diff/RESULTS.md`, committed): **ALL SCENARIOS MATCH**; large: rust 20.2 s / 48.2 MB
vs rattle **13.5 s** / 58.5 MB.

**The perf bug.** First large run: rattle 286 s vs rust 17 s. `diff/scale.py` (10k/25k/50k
probe, reuses `run_diff.serve`) showed per-item cost *growing* with playlist size. Cause:
`fsx::note_created`'s negative-ancestor branch rebuilt the whole `children` HashMap per created
file (the no-`retain` workaround over-applied) — quadratic. Fix: `self.children.remove(&parent)`
— O(1), exactly the oracle's `src/fsx.rs` statement (`HashMap::remove` exists,
`map.rt:322`). 50k: 286 s → 63.4 s. Remaining growth: `find_file_with_url`'s per-item
`is_dir` caches the *root* listing (grows to n), and `note_created`'s state-2 branch re-sorted
that listing per item (hand-rolled merge sort is O(n log n) even on near-sorted input; Rust's
pdqsort exploits the runs). Fix: `sorted_search` (binary search with `name_lt` — every cached
listing is name-sorted and names are unique per directory, so it answers exactly what the
oracle's linear `find` answers) + `Vec::insert` at the found position (no re-sort). 50k:
63.4 s → **12.1 s**; per-item 0.38 → 0.185 ms flat; full pipeline 13.5 s vs rust 20.2 s.
fsx tests 7/7 green; behaviour re-verified by the differential (trees still byte-identical).
Deviations from the oracle are implementation-only (binary search / insert instead of find /
push+sort); results are identical by uniqueness of names in one directory.

**Utf8Stream proof attempt (BRIEF: "parser and UTF-8 checker terminate and never index out of
bounds").** Parser side already covered by `parse_walk` (model). For the UTF-8 validator: added
`loopprobe::utf8_walk` — a `#[total]` core mirroring `http::utf8_prefix` + `seq_ok` (continuation
check inlined as a nested `j` loop with monotonic `status`, reproducing "first bad byte wins").
Invariants (`Invariants.antt`): `loop-i: i ≤ length bytes + 3`, measure `length bytes + 3 - i`;
`loop-j: j ≤ 5`, measure `5 - j` (`need` is literally 2/3/4). Build green on the default tactic.
Negative control: measure broken to `λ now. now.i` → build failed (3 errors) → restored → green.
First attempt (separate `seq_walk(bytes, start, need)` core) could NOT be proved: with `start`
an unbounded argument the `start + j` overflow goal is false (release wrap → in-bounds read of
the wrong element, no panic) — recorded here as the attempt's failure mode; the nested form ties
the index to the list length (`bytes_contains` shape) and discharges. NOT wired into `http`
(the core takes `Vec<u8>`, the shipped scan takes `&[u8]`; the shipped code keeps the same
guards by construction and is pinned by the http crate's 15 tests incl. the 21 MB streaming
download) — same standard as `parse_walk`: model proof + tests, honestly labelled.

Suite after all of the above: 15/15 targets, **230 tests**, uncached.