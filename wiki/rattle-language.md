# Rattle language and std — facts that shape this port

Sources: `/mnt/cache/rattle/src/rattle/docs/GUIDE.md` (Tower clone, read in full),
`skills/rattle/SKILL.md`, `/tmp/iptvsrc/HANDOFF.md` gotcha section (read-only sibling port),
library greps on Tower. Updated as probes land; see `risks-and-approaches.md`.

## Two dialects, and what that means for the layering

- Plain Rattle: every overflow / out-of-bounds / bad cast is a proof obligation; types are
  linear unless `Drop`; contracts (`requires`/`ensures`) are checked by AnTT at build time.
- `#![dialect(Rust)]` (or a `.rs` file): Rust semantics — overflow and OOB panic at run
  time, every droppable type, no proof obligations. "The two dialects can call each other."
- A panic in Rattle aborts the process (SIGILL); no unwinding, no destructors run.
  Stack overflow is SIGTRAP.
- A verified (plain) crate cannot depend on a `proved = False` crate.

Port layering (per BRIEF: "IO code is unproved"):

- Pure-logic crates are plain Rattle with contracts and proofs: config parsing, URL origin
  rewriting (media_url), Python text semantics (pytext), naming/sanitising, M3U parsing,
  path handling, backoff (`next_wait`), orphan-guard decision.
- IO crates are `#![dialect(Rust)]`: fsx (atomic write/rename/remove), http client
  (hand-rolled over TcpStream), emby client, strm writer, log, runner, main binary.
- Dependency direction: IO crates depend on pure crates, never the reverse.
- The BRIEF's required proofs live in the pure crates (see `antt-contracts.md`).

## Crate layout (GUIDE.md)

| Path | Contents |
|---|---|
| `src/` | code + contracts, `.rt` files (`.rs` also allowed, implies Rust dialect) |
| `specs/` | AnTT definitions used by contracts (`specs.name` in clauses) |
| `proofs/` | AnTT proofs (`Lib.antt` may set the default tactic) |
| `lemmas/` | proofs other crates can import |
| `BUILD.bazel` | `rattle_library` / `rattle_binary` / `rattle_test` rules |

- Crate root is `src/lib.rt` or `src/main.rt`; name comes from the Bazel rule.
- `const_eval = True` needed for `thread_local!` or constants/statics that call into the
  library (e.g. `AtomicUsize::new(0)`).
- `o3 = True` on a binary rule for an optimised executable.
- `rattle_test(name = "...", size = "...", crate = ":crate")` (sibling pattern).
- Tests are `#[test]` functions; the build verifies them and fails unless every proof checks.
  Sibling gotcha: tests in the app *binary* crate compile but never run — put tests in
  library crates (this is why the port keeps logic in libraries).

## Build / iterate (skills/rattle/SKILL.md + GUIDE.md)

- Full verify: `bazel build //...` (or `bazel test //...`); fails on any unchecked proof.
- Incremental: `bazel run //PACKAGE:NAME.dev`; `-- --only PREFIX` narrows to functions.
- Skip proofs (forbidden here except where BRIEF sanctions unproved IO): `proved = False`
  in the rule, or `rattle build --unproved` (works without Bazel, supports `--incremental`,
  `--watch`). Rattle makes no guarantees for these builds.
- AnTT CLI: `antt check --allow-holes src/Foo.antt`, `antt check src` (exit 0 = clean),
  `antt info`, `antt type`, `antt nf`, `antt fmt`. Proofs are terms, not tactic scripts:
  there is no `rw`/`simp`/`omega`/`grind` command — `grind_qf` etc. are terms inside proof files.
- Tower builds run in container `rattle-build` (host `/mnt/cache/rattle` = `/work`), with
  `export PATH=/root/.cargo/bin:/usr/local/bin:$PATH`. Builds can exceed the 180 s shell
  timeout: run in background on Tower, log to a file, poll.

## Language semantics that bite

- Operators create obligations (plain Rattle): `+ - * -` (no overflow), `/ %` (non-zero,
  no quotient overflow), `<< >>` (shift < width), `a[i]` (in bounds), `&a[i..j]` (in bounds,
  on char boundaries for strings), `n as u8` (fits; `usize` may be 32 bits unless the crate
  has `#![targets("x86_64-linux")]` — always add this), float ops (no NaN).
- Use `wrapping_add` etc. when wrapping is wanted; `MaybeNan<f64>` for NaN-tolerant floats.
- Linear by default: your own structs need `#[derive(Drop)]` to be droppable; generic code
  that drops a `T` needs a `T: Drop` bound.
- `str`, `[T]`, `dyn Trait` are not standalone types; `&str` / `&[T]` / `Box<dyn Trait>` are
  two-word pointer structs. Generics must explicitly accept them.
- Threads: `thread::spawn(move || ...)` works in dialect(Rust) with `Arc`/`Mutex` (sibling
  pattern). `Mutex::lock()` returns `Result<MutexGuard, PoisonError<...>>` — recover with
  `match lock { Ok(g) => g, Err(poisoned) => poisoned.into_inner() }`. Dropping a
  `JoinHandle` detaches. `lock()`/`join()` need no `unwrap()` in plain Rattle.
- Deadlock-freedom proofs need `Mutex<T, Leveled>` and a `#[total]` main — not applicable
  (our main does IO). We rely on single-threaded design where possible.
- Monomorphisation is optional; generic code can abort at run time if a type is too large /
  too deep (default depth limit 128, `--//bazel:max_type_depth`).
- No unwinding means a panic in the port kills the process like the Rust release build's
  abort-on-panic? No: Rust release unwinds by default. Behaviour parity for panics is not
  required by the BRIEF (it lists env/CLI/bytes/logs/requests, not panic messages), but
  avoiding panics on playlist data is.
- `format!` supports `{}` only in practice (sibling gotcha: no width/precision specs).
- `gen` is a reserved keyword. Sibling gotchas to respect: no `str::replace`/`split_at`
  (hand-roll `replace_all`), `trim_matches`/`trim` return `&str` (`String` has `as_str`,
  `&str` does not), cross-crate imports are per-line item imports
  (`use crate::Item;` one per line), `String::from_utf8(Vec<u8>)` /
  `core::str::from_utf8(&[u8])` for UTF-8 checks.

## Standard library facts

- `std::fs` HAS directory listing (verified on Tower, `library/std/src/fs.rt:37`):
  `pub use directory::{DirEntry, ReadDir, read_dir};` with the implementation in
  `library/std/src/fs/directory.rt` — `read_dir<P: AsPath + Drop>(path) -> io::Result<ReadDir>`,
  `ReadDir: Iterator<Item = io::Result<DirEntry>>` (lazy, 4096-byte getdents64 buffer),
  `DirEntry::{file_name, path, metadata, file_type}` + `DirEntryExt::ino`; contract-backed
  `Logged::read_entries` in `fs/logged.rt:161` for code with claims; raw `getdents`/
  `getdents64` FFI in `library/std/src/os/linux.rt`. → Risk 1 (BRIEF) RESOLVED; probe
  built and ran "ALL PASS".
- `os::linux`: only some system calls; no `mmap`, no `io_uring`. Has `getrandom`
  (sibling used `linux::getrandom(&mut [u8; 8], 0)` for entropy).
- No process starting; `static mut`, `union`, `repr(packed)`, `repr(C)` enums, `asm!`,
  `core::arch`, `include_bytes!`, proc macros, build scripts are all missing.
- TLS: the sibling's httpclient rejects `https://` explicitly ("TLS is not implemented")
  and tests that rejection. Grep of the Rattle library for TLS/ssl is pending (probe);
  plan per BRIEF: reject `https` at startup with a clear error and list it in STATUS.md.
- Library functional contracts are sparse: "you can't prove anything that depends on what
  some iterators yield." → Contracts go on our own pure functions with `specs/` vocabulary;
  don't promise iterator behaviour.
- Verified FFI: a foreign call's contract is taken as an axiom, and a program that foreign
  code calls into needs `proved = False`. We avoid FFI entirely (std `read_dir` instead).
- Excerpts of sibling BUILD pattern (m3u crate):

```python
load("@rattle//bazel:rules.bzl", "rattle_library", "rattle_test")
rattle_library(name = "m3u", deps = ["@rattle//library/std"])
rattle_test(name = "m3u_test", size = "small", crate = ":m3u")
```

## Workspace / build topology (Tower)

- Monorepo clone: `/mnt/cache/rattle/src` (rattle). Do not modify (BRIEF).
- Build copy for this port: `/mnt/cache/rattle/m3u-to-strm` with `MODULE.bazel`:

```python
bazel_dep(name = "rattle")
local_path_override(module_name = "rattle", path = "../src/rattle")
```

- Local repo layout: the Rattle workspace lives under `rattle/` in this repo and is synced
  with tar over ssh to `/mnt/cache/rattle/m3u-to-strm` (host) = `/work/m3u-to-strm`
  (container). The Rust tree stays as spec + differential-test oracle.
- Build command (from container): `docker exec -w /work/m3u-to-strm rattle-build bash -c
  'export PATH=/root/.cargo/bin:/usr/local/bin:$PATH; bazel test //... --test_output=errors'`.
- ssh+docker+bash brace expansion mangles JSON payloads (sibling gotcha): base64-encode
  anything complex sent through that stack.