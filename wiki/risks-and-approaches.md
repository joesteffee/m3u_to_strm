# Risks and approaches — decisions for the Rattle port

Each BRIEF risk gets a decision here. Probes update this file; STATUS.md tracks proved vs open.

## Risk 1: Directory listing — RESOLVED (signature confirmed 2026-12-25)

BRIEF feared Rattle std might lack `read_dir`. It has one, verified on Tower
(`/mnt/cache/rattle/src/rattle/library/std/src/`):

- `fs.rt:37`: `pub use directory::{DirEntry, ReadDir, read_dir};`
- `fs/directory.rt:40`: `pub fn read_dir<P: AsPath + Drop>(path: P) -> io::Result<ReadDir>`
  (`#[partial] #[never_panics] #[unconfined]`); `ReadDir` is an
  `Iterator<Item = io::Result<DirEntry>>` over a fixed 4096-byte `getdents64` buffer —
  lazy, so 225k-entry directories are fine; `.`/`..` are filtered (`is_dots`); a
  vanished directory (ENOENT) ends the listing cleanly.
- `DirEntry`: `file_name() -> OsString`, `path() -> PathBuf`, `metadata()`, `file_type()`,
  `DirEntryExt::ino() -> u64`.
- Contract-backed route for claimed code: `fs/logged.rt:161`
  `Logged::read_entries(&mut [u8]) -> io::Result<usize>` (fills raw entries; `Names`
  parses them) with `specs.fs.*` requires/ensures — the directory.rt doc says programs
  with claims use `Logged::read_entries`.
- Raw fallback exists too: `getdents`/`getdents64` in `std/src/os/linux.rt`.

Approach: use `std::fs::read_dir` in the fsx crate (IO unproved per BRIEF's IO-boundary
pattern); `Logged::read_entries` is the option if AnTT claims over listing are ever needed.
No FFI needed — which also avoids the "verified FFI takes contracts as axioms" trap.
Probe: `//probe:probe` lists/stat's/creates/renames/removes and ran "ALL PASS"; it also
compiles inside `bazel test //...` (57 targets analyzed, build completed).

## Risk 2: TLS / https — RESOLVED by rejection (BRIEF-sanctioned fallback)

No TLS anywhere in the Rattle library (grep for tls/ssl finds nothing functional).
Sibling precedent: its httpclient rejects `https://` with a clear error and tests the
rejection ("TLS is not implemented").

Approach (per BRIEF): reject `https` URLs at startup with a clear error message, and list
https as a regression in STATUS.md. The live config uses `http://` (BRIEF), so behaviour
parity holds for the deployment that matters. Applies to M3U_URL, EMBY_SERVER_URL and
MEDIA_URL_BASE alike.

## Risk 3: Sequential vs pooled Emby calls — DECIDED: sequential

The Rust runner issues Emby API calls per title (one pass = playlist parse → per-item
Emby lookups/writes → orphan scan). Parity requires identical Emby request sequences;
pooling would change request order/timing and complicate the port for no stated need
(playlists are ~225k entries but runs are incremental and capped by MAX_ITEMS_PER_RUN).

Approach: single-threaded sequential client, adapted from the sibling's proven
httpclient (hand-rolled HTTP/1.1 over TcpStream, `Connection: close`, read-to-EOF,
redirect following, `connect_timeout`, IPv6). The BRIEF's "measure on mock later" item:
record wall time of one full pass in the differential test report (Rust vs Rattle) —
that measurement is the evidence; no pooling unless it shows a problem.

## Risk 4 (found during research): No regex engine in Rattle

`src/naming.rs` is 13 Python-exact regexes (leftmost-first, lazy quantifiers, `(?i)`)
whose behaviour is pinned by Python-parity tests. Rattle has no `regex` crate.

Approach: hand-written matcher crate for exactly the syntax used by those patterns
(literals, char classes, `.`, `*`, `+`, `?` greedy+lazy, `{n,m}`, alternation, groups,
`^`/`$`, `(?i)`), plus a differential test against the Rust binary's naming outputs on
the parity fixture. The matcher is pure logic → candidate for the naming proof
(no `/`, no NUL, never `""`/`"."`/`".."`). If a pattern proves intractable, fall back to
per-pattern hand-written scanners with the same parity tests. Decide after reading
naming.rs tests in full.

## Risk 5: JSON parsing (Emby API responses)

Rust uses serde_json; Rattle has none. Sibling's `json` crate (928 lines, hand-rolled
parser + serializer) is the copy-adapt source. Emby responses are simple (arrays of
objects with string/number/bool fields); the sibling crate already handles that shape.

## Risk 6: HTTP client

Sibling `httpclient` (1611 lines) is proven-in-use: GET with redirects (up to 10),
`Connection: close` + read-to-EOF, `connect_timeout(Duration)`, IPv6, and
`OpenStream::pipe_to` for streaming to a `Write` sink (HANDOFF gotcha list). The port's
playlist download (80+ MB, streamed to disk, 3600 s read timeout) maps onto
open-stream + pipe_to. Adapt, don't rewrite. Note: sibling requests carry no auth;
Emby calls need an `X-Emby-Token` header — check the sibling's extra-header support
(`get_with_headers` exists per lib.rt:90-96).

## Risk 7: Time, sleep, threads

Proven by sibling usage in dialect(Rust): `thread::sleep(Duration::from_secs(..))`,
`SystemTime::now().duration_since(UNIX_EPOCH)`, `thread::spawn(move || ..)` with
`Arc`/`Mutex`, `Mutex::lock()` → `Result<MutexGuard, PoisonError>` (recover via match).
`std::time` exposes `Duration`, `SystemTime`, `UNIX_EPOCH` (grep of `std/src/time.rt`).
The daemon loop (interval sleep, backoff doubling to 24 h) uses sleep + SystemTime only.

## Risk 8: M3U parsing semantics

The port's `playlist.rs` reproduces Python `str.splitlines()`/`str.strip()` quirks
(pytext.rs) — NOT the sibling m3u crate's Go-compatible semantics. The sibling m3u crate
is still useful as a structural template (Tag/Track/Playlist shape, marshall_bytes,
golden-test pattern) but parsing rules must come from playlist.rs + pytext.rs.
Proof obligation: parser terminates, no OOB indexing (loop invariants + measure in
`proofs/Invariants.antt`).

## Risk 9: Tests in library crates, not the binary

Sibling HANDOFF: tests in the app binary crate compile but never run. All unit tests and
the e2e suite live in library crates (`rattle_test` rules per crate); the app crate stays
thin (arg parsing → config → runner call). Mock server for e2e: sibling's
`tests/e2e/mock_provider.py` pattern (python3 mock, no external deps) + run_e2e.py driver.

## Risk 10: Build environment friction

- Rattle does not build on this Mac; all builds run on Tower in `rattle-build`.
- 180 s shell timeout: long builds go background on Tower (`nohup ... > log`), poll the log.
- ssh+docker+bash mangles JSON/braces: base64-encode payloads sent through the stack.
- `read_file` on this Mac served stale content earlier in the session; verify file state
  with git/wc when in doubt.

## Open questions (update as probes land)

1. ~~Does `read_dir` iterate lazily and support 225k-entry directories without
   pathological memory use?~~ ANSWERED (2026-12-25, read off `fs/directory.rt`): lazy
   `Iterator` over a fixed 4096-byte `getdents64` buffer — no whole-listing allocation;
   `.`/`..` filtered; ENOENT mid-listing ends the listing cleanly. (A generated
   large-directory probe run is still worth doing at pipeline-test time.)
2. Exact fs API surface in Rattle std: `rename`, `remove_file`, `remove_dir_all`,
   `create_dir_all`, `File::create/write_all/sync_all`, `metadata`, `symlink`? (grep fs.rt)
3. `Path`/`PathBuf` API: `join`, `parent`, `file_name`, `extension`, `set_extension`?
   (grep path.rt) — needed by paths.rs/fsx.rs ports.
4. Does AnTT handle the parser's loop invariants within step limits at 225k-entry scale?
   (Proofs are about the code, not the data, so expected fine; watch build times.)