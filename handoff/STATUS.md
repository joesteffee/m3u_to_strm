# m3u-to-strm Rattle port — status

STATE: IN PROGRESS

Last updated: 2026-12-24 — reviewer's two items DONE (`rattle/` committed as 8e830ce; the
`next_wait` lower bound is now PROVED by AnTT after the `.max(interval)` restructure).
`policy` 6/6 + `media_url` 9/9 re-verified green on Tower this session.

**Spec change (2026-12-24, from the owner): deduplication was removed from the Rust source,
now 2.2.0 and merged into this branch. Do not port it or EMBY_NATIVE_PATHS. See BRIEF.md.**

## Where we are

Step 0 research is done and committed (wiki/). The Bazel + Rattle toolchain is validated on
Tower. Two production crates are green on Tower: **`policy`** (the backoff `next_wait` and
orphan-guard `too_many_orphans` arithmetic lifted out of `runner.rs`, with AnTT contracts /
proofs and six unit tests) and **`media_url`** (origin rewriting + live-entry handling, nine
unit tests mirroring `src/media_url.rs`). This also settled the open dialect question:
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

## Next (in order)

1. **naming (sanitize)** — 16 Python-derived regexes have no Rattle regex equivalent; hand-roll
   as char loops. Acceptance oracle: tests/fixtures/parity.json (388 recorded cases; the naming
   group is ~192: safe_filename, parse_movie_name, parse_series_name, extract_season_episode,
   extract_country_code, should_filter_channel, extract_content_id, convert_to_emby_path).
   AnTT proof required: sanitized name has no '/' and no NUL, and is never "" / "." / "..".
2. **playlist (M3U parse)** — only 2 simple regexes (tvg-name="...", group-title="..."),
   hand-writable as key="value" extraction. Termination / no-OOB proof via `#[total]`.
3. **pytext (UTF-8 stream check)** — termination / no-OOB proof via `#[total]` (BRIEF proof #4).
   Research already done (keep): unify the two Rust split paths into ONE byte scan that checks
   full multi-byte sequences and never splits on a lone 0x85 / 0xE2; `py_trim`'s
   `trim_matches(|c| c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c))` maps onto Rattle's
   `impl<F: FnMut(char)->bool + Unconditional + Drop> Pattern for F` (patterns.rt:231); Rattle
   supports `\u{...}` in both hex cases; `&str::windows` is missing so slice by explicit index;
   test vector `py_split_lines("é⁅\u{2045}x") == vec!["é⁅⁅x"]`. OPEN: does `vec![]` + `assert_eq!`
   on `Vec<&str>` work in Rattle (sibling has zero `vec!` usage)? Verify before relying on it.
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
- sanitized name: no '/', no NUL, never "" or "." or ".."  → NOT YET (naming crate).
- parser + UTF-8 checker terminate, no out-of-bounds indexing  → NOT YET (playlist/pytext).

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
- policy unit tests: 6/6 pass; media_url unit tests: 9/9 pass (`bazel test //policy:policy_test
  //media_url:media_url_test`, re-run this session — see Test commands for the real output).
- Port-specific proofs (sanitize, parser/UTF-8 termination): NOT YET WRITTEN.

## Regressions

- TLS/https: the sibling HTTP client is http:// only. The production upstream is plain
  http:// so no TLS is needed for parity. Pending decision: whether to reject https URLs at
  startup with a clear error. (Not yet done.)

## Blockers

(none)

## Test commands

- Sync: `cd rattle && tar czf - policy media_url | ssh -o BatchMode=yes tower 'tar xzf - -C /mnt/cache/rattle/m3u-to-strm'`
- `ssh tower 'docker exec -w /work/m3u-to-strm rattle-build bash -c "export
  PATH=/root/.cargo/bin:/usr/local/bin:\$PATH; bazel test //policy:policy_test
  //media_url:media_url_test --test_output=all --nocache_test_results 2>&1 | tail -60"'`
  → prints `ok <crate>::<test>` per test; `6 passed, 0 failed` (policy) and `9 passed, 0 failed`
  (media_url); the theorem step re-proves the next_wait bounds and the orphan guard. (Builds are
  ~3-13 s when std is cached; ~20 s for both targets with the theorem step.)
- `bazel run //probe:probe` → "ALL PASS".