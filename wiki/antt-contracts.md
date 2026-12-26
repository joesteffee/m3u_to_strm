# AnTT contracts and proofs — workflow for this port

Sources: `skills/antt/SKILL.md`, `skills/rattle/SKILL.md`, `rattle/docs/GUIDE.md` (all read
in full; mirrored under `~/.hermes/cache/scratch/rattle-research/tower/`).

## House rules (from the skills, verbatim intent)

- Never get a pass by weakening a contract, strengthening a `requires`, or adding
  `proved = False`, `unproved` or axioms, unless asked to. (The BRIEF sanctions unproved
  IO crates; the pure-logic crates and their proofs are not exempt.)
- If a claim can't be proved, say which goal is open and why (STATUS.md "Proved / unproved").
- Proofs are terms — there are no tactic scripts. `rw`, `simp`, `omega`, `grind` are not
  commands; `grind_qf` and friends are terms used inside proof files.

## Contract syntax (GUIDE.md "Contracts")

```rattle
#[total]
pub fn max(x: u8, y: u8) -> u8
    ensures { result ≡ specs.larger x y }
{
    if x < y { y } else { x }
}
```

- Clause text is an AnTT proposition; it never runs. AnTT applies without parentheses:
  `specs.larger x y` ≡ `specs::larger(x, y)`.
- Names in scope inside clauses: each argument by name; `result` (return value);
  `specs` (the crate's own `specs/` AnTT library); `types` (generated AnTT definitions of
  the crate's types/constants, e.g. `types.LIMIT`); a prelude of common definitions
  (numbers, lists, logic). Extra imports: `ghost { from .. use .. };`.
- Clauses cannot call Rattle functions — the vocabulary lives in `specs/`.
- Attributes: `requires { P }` (callers prove P; nothing at run time), `ensures { Q }`
  (holds if the function returns), `#[never_panics]`, `#[total]` (no panic + terminates
  unless a thread is starved; total code does no IO), `#[unconfined]` (may exit/do IO).
  Crate defaults: `#![total]` / `#![never_panics]`; `#[partial]` opts a function out.
  Rust-dialect crates default to `#[unconfined]`.
- A function with no contract: no UB, no IO except through arguments/statics, but may
  panic or diverge.
- References: `x.now` is what a `&` points to; for `&mut`, `x.old` is before the call and
  `x.new` at borrow end. Example: `pub fn push(&mut self, value: T)
  ensures { self.new ≡ self.old ++ [ value ] }`.
- Notation: `≡` equality, `×` and, `⊎` or, `→` implies, `ℕ`/`ℤ` types, `<ℤ`-style signed
  comparison (`x <ℤ pos 100`), `++` list append, `λ` lambdas. Clauses see mathematical
  values: `u8` is a natural number, `Vec` is a list.
- Invariants and models for your own types:

```rattle
use std::marker::Model;
#[derive(Drop)]
pub struct Even { n: u8, ghost even: { n % 2 ≡ 0 } }
impl Model for Even { ghost Value = { ℕ }; ghost Even = { λ n. n }; }
```

  Code creating/modifying the type proves the `ghost` invariant; users may assume it.

## Specs vocabulary (specs/Lib.antt pattern)

```antt
from Prim.Native.Nat use ℕ
from native.Bool use ltb
from std.Bool use cond

abbrev pub larger : ℕ → ℕ → ℕ
larger x y = cond (ltb x y) y x
```

`abbrev` lets proofs see through the name to its definition. Every AnTT file needs its
import block (`from Prim.Native.Nat use suc, zero` etc. as used).

## Proofs (proofs/*.antt)

Default tactic file `proofs/Lib.antt` (answers every goal you don't prove yourself):

```antt
mod proofs {𝓁} where
pub from Rattle.core.specs.Lemmas.Auto use auto as default_tactic
```

Per-function proof shape (from the GUIDE's `max` example):

```antt
from RattleGenerated.Prelude use ThisTarget
mod proofs ⦃this_target : ThisTarget⦄ where
use Rattle.<crate>.crate.needs as needs
pub max {𝓁} : needs.max-needs {𝓁}
max = record { returns = λ known. elim known.if-x-y.branch [ inl way ↦ grind_qf | inr way ↦ grind_qf ] }
```

- The compiler generates a record type `needs.<fn>-needs` with one field per goal; a proof
  is a value of that type (fill in the struct).
- `λ known. ..` — `known` holds the facts available at that point (e.g. which `if` branch
  was taken: `known.if-x-y.branch`).
- `elim` matches on the branch fact; each arm discharges with a term like `grind_qf`
  (equality + arithmetic search).
- `?` anywhere = hole; the build prints what is needed there. `antt check --allow-holes`
  accepts holes while iterating (`.dev` runs stand in for it in a Rattle crate).
- `prove! { fact };` in a function body adds a named goal `known.prove` for later goals.
- Loop invariants and termination measures live in `proofs/Invariants.antt`
  (REFERENCE.md "a-loop" has a full example). This is where the playlist parser's
  termination proof goes — working examples: `rattle/loopprobe/proofs/Invariants.antt`
  (index-only cores) and `tests/programs/{counter,vec/app}/proofs/Invariants.antt`.
- First two lines of every proof file (`from RattleGenerated.Prelude use ThisTarget`,
  `mod proofs ⦃this_target : ThisTarget⦄ where`) and the `{𝓁}` level parameter are
  boilerplate; the crate name appears in `Rattle.<crate>.crate.needs`.

## Commands

- In a Rattle crate: `bazel run //PACKAGE:NAME.dev` (add `-- --only PREFIX`) — incremental
  recheck; done when `bazel build` exits 0.
- Standalone AnTT: `antt check --allow-holes src/Foo.antt`, `antt check src` (exit 0 =
  clean), `antt info`, `antt type`, `antt nf`, `antt fmt`.
- Loop discipline (skill): give every loop its invariant first; write spec/code/contracts,
  put the default tactic line in `proofs/Lib.antt`, then iterate on `.dev`.

## Required proofs for this port (BRIEF, minimum)

Mapped to the crates that will own them:

1. `next_wait` never below the interval and never above `max(interval, 86400)`
   → backoff crate (pure extraction of runner.rs logic).
2. Orphan guard never permits removal above the limit (beyond the 50-file allowance)
   → orphan-guard crate (pure extraction of runner.rs/strm.rs decision logic).
3. Sanitised name contains no `/` and no NUL, and is never `""`, `"."` or `".."`
   → naming crate.
4. Playlist parser + UTF-8 checker terminate and never index out of bounds
   → playlist/pytext crates (loop invariants + measures in `proofs/Invariants.antt`).

Approach per claim: define the vocabulary in `specs/` (e.g. `specs.sanitised name`
predicates), state `ensures` on the pure function, prove with `grind_qf` terms where
possible; for loops, state the invariant in `proofs/Invariants.antt` and a decreasing
measure. If a goal turns out to be open (e.g. AnTT step limits on the 225k-entry parser),
record it honestly in STATUS.md — do not weaken the contract to close it.

## Status

As of 2026-12-25 (see handoff/STATUS.md for the full record):

- PROVED: `policy::next_wait` both bounds + `too_many_orphans` (in-crate `#[total]`,
  `proofs/Lib.antt`).
- PROVED (index-only loop cores, scratch crate `rattle/loopprobe/`): `chars_start_with`
  (playlist `starts_with`), `attr_value_range` (extract_quoted_attr's nested search loops),
  `bytes_contains` (pytext `contains_ignore_ascii_case`), `parse_walk` (playlist `parse`
  line-loop index walk). Each `#[total]` with `loop-<var>` invariants + decreasing measures,
  default tactic only, each negative-controlled. Required-proof #4's index arithmetic is
  discharged; the `String`/`Vec` building around the cores and `Utf8Stream` remain open.
- NOT proved (scoped honestly): naming sanitisation (`safe_filename("..") == ".."` is pinned
  by parity.json — clause unachievable without breaking parity), `py_trim`/`py_split_lines`
  char-boundary slicing, `media_url` char-boundary reasoning, all IO crates.

Nothing weakened: no `requires` was strengthened, no `proved = False`/axioms added. The one
near-miss (a false `start ≤ length cs` invariant for empty needles) was fixed by weakening the
*invariant* to the true `start ≤ length cs + 1`, not by touching a contract.