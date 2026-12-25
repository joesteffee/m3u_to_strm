# m3u-to-strm Rattle port — status

STATE: IN PROGRESS

Last updated: 2026-12-24 (session 5 — first real crate `policy` is GREEN on Tower: AnTT
proofs + 6 unit tests, `bazel test //policy:policy_test` → 6 passed, 0 failed)

**Spec change (2026-12-24, from the owner): deduplication was removed from the Rust source,
now 2.2.0 and merged into this branch. Do not port it or EMBY_NATIVE_PATHS. See BRIEF.md.**

## Where we are

Step 0 research is done and committed (wiki/). The Bazel + Rattle toolchain is validated on
Tower. The **first production crate (`policy`) is green on Tower**: the backoff (`next_wait`)
and orphan-guard (`too_many_orphans`) arithmetic lifted out of `runner.rs`, with AnTT
contracts/proofs and six `#[test]` unit tests. This also settled the open dialect question:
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
  - `next_wait(interval, failures)` — `ensures { result ≤ max interval 86400 }`. Upper bound
    **PROVED** by `grind` (policy/proofs/Lib.antt). The matching lower bound `interval ≤ result`
    is **UNPROVED** (tactic limits, see below); it is checked by a unit test instead.
  - `too_many_orphans(orphans, total, max_percent)` — full ensures **PROVED** automatically by
    Lemmas.Auto (no hand-written proof needed).
  - Six `#[test]` unit tests pin the exact Rust-oracle values (src/runner.rs): first failures
    wait the plain interval, doubling sequence (120/240/480/960), the 24 h cap, the lower
    bound across the failure range, and the orphan guard's 50-file allowance + percent
    thresholds. All six pass.
  - Header is `#![dialect(Rust)]` + `#![targets("x86_64-linux")]`. BUILD.bazel uses
    `rattle_library` + `rattle_test(crate = ":policy")`, matching the sibling exactly.

## Reviewer note (2026-12-24 18:35) — do these two first

The previous run was cut off at 15:36 because the model output fell into a repetition loop.
Nothing was lost, but `rattle/` had never been committed.

1. Commit `rattle/` and this file to the local `rattle` branch now, and commit after every
   crate that turns green. Leave out bazel logs and `._*` files.
2. The `next_wait` lower bound is provable without any power lemma. End the function with
   `.max(interval)` after the `.min(...)`: the result is the same for every input, because
   factor >= 1 already keeps it at or above the interval, and `interval ≤ result` then
   follows from max alone. Put `(interval ≤ result) × (result ≤ max interval 86400)` in the
   ensures, keep the tests, and update the "UNPROVED" entries and the doc comment.
   If it still fails after a few attempts, record what you tried and move on.

## Next (in order)

1. **naming (sanitize)** — 16 Python-derived regexes have no Rattle regex equivalent; hand-roll
   as char loops. Acceptance oracle: tests/fixtures/parity.json (388 recorded cases; the naming
   group is ~192: safe_filename, parse_movie_name, parse_series_name, extract_season_episode,
   extract_country_code, should_filter_channel, extract_content_id, convert_to_emby_path).
   AnTT proof required: sanitized name has no '/' and no NUL, and is never "" / "." / "..".
2. **playlist (M3U parse)** — only 2 simple regexes (tvg-name="...", group-title="..."),
   hand-writable as key="value" extraction. Termination / no-OOB proof via `#[total]`.
3. **pytext (UTF-8 stream check)** — termination / no-OOB proof via `#[total]` (BRIEF proof #4).
4. **media_url, paths, config** — percent-encoding, path joining, env parsing + validation.
5. **IO crates** (`#![dialect(Rust)]`, unproved like sibling): fsx (atomic write + rename),
   http (hand-rolled HTTP/1.1 over raw TCP, adapt sibling httpclient), emby client, strm, log
   (hand-rolled civil-from-days for the timestamp), runner, app/main.
6. **Differential test**: Rust oracle (rust:1-bookworm, `cargo test --locked` → binary) vs
   Rattle on the same fixtures + a large generated playlist; output trees byte-identical;
   record time + memory for both.
7. Commit locally to `rattle` in small steps. Never push. Never touch main. No credentials or
   private hostnames in files (public repo).

## AnTT proofs required by BRIEF (at minimum)

- next_wait never < interval and never > max(interval, 86400)
  → upper bound PROVED (grind); lower bound UNPROVED, covered by a test (escape hatch).
- orphan guard never permits removal above limit (beyond the 50-file allowance) → PROVED (auto).
- sanitized name: no '/', no NUL, never "" or "." or ".."  → NOT YET (naming crate).
- parser + UTF-8 checker terminate, no out-of-bounds indexing  → NOT YET (playlist/pytext).

Do not weaken a contract, add an axiom, use `proved = False`, or skip a test to get green.
List unproved items here honestly. IO code is not proved.

## Proved / unproved

- Toolchain + AnTT pipeline: PROVEN working (smoke `max` contract builds; std theorems check).
- Runtime API surface: PROVEN by probe (all groups PASS).
- **policy::next_wait upper bound `result ≤ max interval 86400`: PROVED (grind).**
- **policy::next_wait lower bound `interval ≤ result`: UNPROVED.** grind_qf and grind both
  fail because they cannot evaluate Nat exponentiation (`2 ^ n`); grind reports it "did not
  look into the power terms." `Lemmas/Numbers/Elementary/Powers.antt` holds real-power lemmas
  only (nothing yields `1 ≤ 2^n`). There is no `sorry`/admission keyword, and the per-crate
  `proved = False` / `--unproved` switch is too blunt (it would also drop the proved orphan
  guard). Taken the BRIEF escape hatch: kept the test, listed here. Covered by the unit test
  `next_wait_never_drops_below_the_interval`.
- **policy::too_many_orphans (full ensures): PROVED (Lemmas.Auto, no hand proof).**
- policy unit tests: 6/6 pass (`bazel test //policy:policy_test`).
- Port-specific proofs (sanitize, parser/UTF-8 termination): NOT YET WRITTEN.

## Regressions

- TLS/https: the sibling HTTP client is http:// only. The production upstream is plain
  http:// so no TLS is needed for parity. Pending decision: whether to reject https URLs at
  startup with a clear error. (Not yet done.)

## Blockers

(none)

## Test commands

- Sync: `cd rattle && tar czf - policy | ssh -o BatchMode=yes tower 'tar xzf - -C /mnt/cache/rattle/m3u-to-strm'`
- `ssh tower 'docker exec -w /work/m3u-to-strm rattle-build bash -c "export
  PATH=/root/.cargo/bin:/usr/local/bin:\$PATH; bazel test //policy:policy_test
  --test_output=all --nocache_test_results 2>&1 | tail -30"'`
  → prints `ok policy::<test>` per test and `6 passed, 0 failed`; the theorem step re-proves
  the next_wait upper bound and the orphan guard. (Builds are ~3-13 s when std is cached.)
- `bazel run //probe:probe` → "ALL PASS".