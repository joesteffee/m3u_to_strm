# m3u-to-strm Rattle port — status

STATE: IN PROGRESS

Last updated: 2026-12-24 11:20 PST (session 3, after owner's dedup-removal merge)

**Spec change (2026-12-24, from the owner): deduplication was removed from the Rust source, now
2.2.0 and merged into this branch (HEAD 7fb8acc). Do not port it or EMBY_NATIVE_PATHS. See BRIEF.md.**

## Where we are

Resumed after compaction. Verified repo state: branch `rattle`, HEAD 7fb8acc, clean tree,
Cargo.toml version 2.2.0, src/dedup.rs gone, 14 modules / ~4.3k lines of Rust spec left.
File reads in this session confirmed current content (lib.rs 20 lines, config.rs 357 lines).
No Rattle code written yet. This file is the resume point.

## Done

- Read handoff/BRIEF.md (current version incl. owner's dedup-removal note) and confirmed repo state.
- Tower reachable: `ssh -o BatchMode=yes tower` -> hostname Tower.
  Workspace /mnt/cache/rattle; sources /mnt/cache/rattle/src (rattle monorepo clone);
  build container `rattle-build` (host /mnt/cache/rattle = container /work).
- Research docs mirrored locally under
  ~/.hermes/cache/scratch/rattle-research/{tower,iptvsrc}/ (read-only reference).
- Read in full: handoff/BRIEF.md, handoff/STATUS.md, tower AGENTS.md,
  skills/rattle/SKILL.md, skills/antt/SKILL.md, sibling HANDOFF.md gotcha sections,
  sibling MODULE.bazel, sibling crate inventory (10 crates, ~14.2k lines of .rt).
- Confirmed sibling build/test invocation pattern and the library-vs-binary test gotcha.

## Next (in order)

1. Finish Step 0 research: Rattle GUIDE.md (chunked reads), REFERENCE.md sections as needed;
   study sibling crates json/, httpclient/, httpcommon/, m3u/, tests/e2e (copy-and-adapt
   candidates). Then write wiki/ pages:
   - wiki/rattle-language.md (language + std facts that shape the port)
   - wiki/antt-contracts.md (contracts/proofs workflow, clauses, gotchas)
   - wiki/risks-and-approaches.md (directory listing, TLS, thread pool -> decisions)
2. Risk probes BEFORE porting (small programs, build in rattle-build container):
   a. Directory listing: find getdents/readdir in rattle/library (os/linux), else FFI.
   b. TLS: confirm std has no TLS; plan https rejection at startup with clear error.
   c. Sequential-vs-pooled Emby calls: measure on mock later; note design choice.
3. Scaffold build copy: /mnt/cache/rattle/m3u-to-strm, MODULE.bazel with
   local_path_override path "../src/rattle", crates mirroring sibling layout.
   Sync with tar over ssh. Build commands (180s timeout! run long builds in background on
   Tower, log to file, poll):
   docker exec -w /work/m3u-to-strm rattle-build bash -c 'export PATH=/root/.cargo/bin:/usr/local/bin:$PATH; bazel test //... --test_output=errors 2>&1 | tail -60'
4. Port crates (pure logic first, with contracts + proofs):
   config, media_url (percent-encoding), naming (sanitize), pytext (UTF-8 check),
   playlist (M3U parse), paths, backoff/next_wait, orphan guard, log wording.
   IO crates unproved: fsx (atomic write, rename), http client (hand-rolled, http only),
   emby client, strm, runner, main.
5. AnTT proofs required by BRIEF (at minimum):
   - next_wait never < interval and never > max(interval, 86400)
   - orphan guard never permits removal above limit (beyond 50-file allowance)
   - sanitized name: no '/', no NUL, never "" or ".."  (dedup-related claims dropped with 2.2.0)
   - parser + UTF-8 checker terminate, no OOB indexing
6. Tests: port every Rust unit test, tests/parity.rs, tests/pipeline.rs as e2e with mock
   server (tests must live in library crates - in the sibling repo, tests in the app binary
   crate compile but never run). Differential test: Rust (rust:1-bookworm container,
   cargo test --locked -> binary) vs Rattle on same fixtures + large generated playlist;
   output trees byte-identical; record time and memory for both.
7. Commit locally to `rattle` in small steps. Never push. Never touch main.
   No credentials or private hostnames in files (public repo).

## Constraints (from BRIEF, do not violate)

- Never touch live systems: no stop/restart/rebuild/reconfigure of IPTV-Proxy or m3u_to_strm
  containers; do not read/write their library or appdata folders; never contact the IPTV
  provider or live proxy. Mock servers only.
- Do not modify /tmp/iptvsrc, /mnt/cache/rattle/iptv-proxy, /mnt/cache/rattle/deploy-throttle,
  /mnt/cache/rattle/src. Do not publish images.
- No `proved = False`, no axioms, no weakened contracts, no skipped tests to get green.
  Unproved items: list here honestly.
- Include commit c0cc4c2 behaviour: 3600 s idle timeout, backoff doubling to 24 h,
  MAX_ORPHAN_PERCENT mass-deletion guard. Do NOT port dedup/EMBY_NATIVE_PATHS (removed in 2.2.0).
- Playlists 80+ MB, ~225k entries: stream downloads to disk; avoid quadratic work
  (no linear-scan maps).
- Behaviour must stay identical: env vars, defaults, validation, CLI flags, exit codes,
  on-disk layout and bytes, log wording, Emby requests, M3U caching, atomic downloads,
  UTF-8 rejection.

## Proved / unproved

(none yet)

## Regressions

(none yet; TLS/https support pending probe - if unsupported, must reject https at startup
with clear error and list here)

## Blockers

(none)

## Test commands

(none run yet)