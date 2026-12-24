# Rebuild m3u_to_strm in Rattle, hardened and tested with AnTT

Owner's request: "rebuild all of m3u_to_strm with AnTT testing in Rattle."
Rattle is Anthropic's Rust-like, dependently typed language; AnTT is its proof assistant, used
for `requires`/`ensures` contracts and proofs. The current program is Rust (src/, tests/) and is
the specification. Replace it completely; do not leave Rust in the shipped binary.

## Step 0: research first (owner's standing rule)
Before writing code, research and save findings in `wiki/` in this repo (short Markdown pages with
sources): Rattle language and std, AnTT contracts and proofs, and best approaches for the risks
below. Local docs are the best source and are newer than your training data. On Tower:
`/mnt/cache/rattle/src/{AGENTS.md,skills/rattle,skills/antt,rattle/docs/GUIDE.md,rattle/docs/REFERENCE.md}`.
Also read the owner's finished Rattle port of a sibling project, which is the pattern to follow:
`/tmp/iptvsrc` on this Mac (also https://github.com/joesteffee/iptv-proxy, branch `rattle`):
DESIGN.md, HANDOFF.md (lists language gotchas), json/, httpclient/, httpcommon/, m3u/ and
tests/e2e. Copy and adapt its crates instead of rewriting them.

## Where things are
- Work here: /Users/jsteffee/Perplexity/m3u_to_strm, branch `rattle`.
- Rattle does not build on this Mac. Build on Tower in the container `rattle-build`:
  `ssh -o BatchMode=yes tower`. Host /mnt/cache/rattle is /work in the container.
  Put your build copy in /mnt/cache/rattle/m3u-to-strm (= /work/m3u-to-strm) and sync to it with
  tar over ssh. MODULE.bazel uses local_path_override path "../src/rattle".
  `docker exec -w /work/m3u-to-strm rattle-build bash -c 'export PATH=/root/.cargo/bin:/usr/local/bin:$PATH; bazel test //... --test_output=errors 2>&1 | tail -60'`
  Commands may time out after 180 s: run long builds in the background on Tower, log to a file, poll it.
- The Rust version builds on Tower with the `rust:1-bookworm` image (cargo test --locked). Use that
  binary as the oracle for differential tests.

## What must stay identical
Environment variables, defaults and validation, CLI flags and exit codes, on-disk layout and
bytes, log wording, Emby requests, M3U caching, atomic downloads, UTF-8 rejection.
Include the newest behaviour (commit c0cc4c2): 3600 s idle timeout, backoff doubling to 24 h after
repeated failures, and MAX_ORPHAN_PERCENT, which stops mass deletion from a partial playlist.
README.md and `src/main.rs` USAGE describe the contract. Playlists are 80+ MB with about 225,000
entries: stream downloads to disk and avoid quadratic work (no linear-scan maps).

Owner's change, 2026-12-24: native-library deduplication (src/dedup.rs, EMBY_NATIVE_PATHS, the bulk
Emby library scan) was removed on `main` and is merged here. Do NOT port it. The Rust tree at the
merge commit, version 2.2.0, is the specification and the oracle.

## Known risks: settle these first, with small probes
1. Directory listing: a quick search found no `read_dir` in Rattle's std (it does have rename,
   remove_file, remove_dir, create_dir, metadata/modified). Look for getdents in library/os or use
   the documented FFI route. Without it the port is impossible, so prove this works first.
2. TLS: the sibling's HTTP client is http:// only. The live setup uses http://, but Rust supports
   https://. If you cannot support it, reject https URLs at startup with a clear error and list
   it as a regression in STATUS.md. Never fall back silently.
3. Emby calls run on a small thread pool in Rust; a sequential version must not be drastically slower.

## AnTT expectations
Pure logic (config parsing, percent-encoding, UTF-8 stream check, M3U parsing, naming, path
sanitising, URL rewriting, backoff and orphan limit) goes in crates with contracts and proofs.
Prove at least:
- next_wait is never below the interval and never above max(interval, 86400);
- the orphan guard never permits removal above the limit (beyond the 50-file allowance);
- a sanitised name contains no '/' or NUL and is never empty, "." or "..", so no generated path
  escapes its library folder;
- the parser and UTF-8 checker terminate and never index out of bounds.
Do not weaken a contract, add an axiom, use `proved = False`, or skip a test to get to green. If a
proof is out of reach, keep the test, and list it as unproved in STATUS.md. IO code is not proved.
A contract that compiles is not a test: check that every test target really runs. In the sibling
repo, tests inside the app binary crate compile but never run, so put tests in library crates.

## Tests
- Port every Rust unit test, tests/parity.rs and tests/pipeline.rs (as an e2e runner with a mock server).
- Differential test: run the Rust and Rattle binaries on the same fixtures and a large generated
  playlist; the output trees must match byte for byte. Record time and memory for both.

## Limits
- Do not touch live systems: never stop, restart, rebuild or reconfigure the containers IPTV-Proxy
  or m3u_to_strm, and do not read or write their library or appdata folders. Never contact the IPTV
  provider or the live proxy; the provider is currently blocking us and extra requests make it worse.
  Use mock servers only.
- Do not modify /tmp/iptvsrc, /mnt/cache/rattle/iptv-proxy, /mnt/cache/rattle/deploy-throttle or
  /mnt/cache/rattle/src. Do not publish images.
- Commit locally to `rattle` in small steps. Do not push, and do not touch `main` (pushing main
  publishes the live image). The repo is public: no credentials or private hostnames in files.
- Work alone; do not start other agents.

## Reporting
Keep handoff/STATUS.md current after each milestone, so another session can resume from it: done,
next, test commands with real output counts, what is proved and what is not, regressions, blockers.
Work until everything above is finished. When it is, put `STATE: DONE` on the first line of
STATUS.md. If truly blocked, put `STATE: BLOCKED` and why. Otherwise keep `STATE: IN PROGRESS`.
Report only results you saw in command output.
