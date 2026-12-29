# NICK | Native Intelligence Compiler Kit

**NickLabs · Architecture contract · Revision 2 · 29 December 2026**  
**Target** — First compiler, v0.0.1  
**Status** — **LOCKED** for v0.0.1. Supersedes Revision 1. A change to this baseline requires Nick’s explicit approval and a new revision. Preserve this document in the implementation repository. No implementation, release or benchmark result is asserted.

> Give the model the decisions that require judgment. Give the compiler the work it can reproduce. Keep enough evidence to tell the difference.

## 01 / What the first compiler must demonstrate

NICK is a programming language designed primarily for AI authors. Its research goal is to reduce total inference per verified change while preserving correctness and reviewability. This first compiler establishes a deterministic baseline.

An author can express a computation in one line, receive a precise diagnostic, repair the program by reference, and execute the corrected result. The same source, compiler version and options must produce the same program and diagnostics with every model disconnected.

The first acceptance case is Nick’s original example, specialized to checked integers so the expected result is exact.

```nick
fn compute(xs: [i32]) -> i32 =
    xs |> filter(x => x > 0) |> map(x => x * x) |> sum
```

For input `[-4, 0, 2, 3]`, the answer is **13**. The implementation must also accept other valid expressions in the grammar. Matching a known example by name or source text fails conformance.

**Reading guide.** Sections 02–06 define the locked v0.0.1 acceptance boundary. Sections 07–09 preserve the larger architecture and evaluation plan. They add no work to the first compiler. Section 10 records decisions and open questions. “Must” applies within the scope of its section.

**Authority.** This document does not start a campaign, choose a machine, change a repository or authorize deployment. Dory is the intended first implementer. The host language and development tools remain open. No existing NickLabs service is a runtime dependency.

## 02 / Architecture and ownership

| Layer | Owns | Interface and invariant |
|---|---|---|
| L1 · Language | Meaning of types, operators, errors, effects and evaluation order | Check a candidate graph and return typed definitions or diagnostics. A model cannot change the rules during a build. |
| L2 · Program store | Definitions, revisions, dependencies, holes and associated evidence | Read a snapshot, propose a change, validate it, publish atomically or leave the original untouched. |
| L3 · Authoring and execution | Projections, agent commands, diagnostics, lowering and execution | Present the same program to authors and backends. Every executable comes from an identified, checked snapshot. |

**First implementation.** These may be modules in one process. A single in-memory graph, one editable text projection and a portable instruction stream executed by a small reference runner suffice. Compilation must produce a distinct inspectable instruction stream. Execution consumes that stream without rereading source or consulting a model. The instruction encoding is internal.

**Separation.** Compilation is a deterministic function of the supplied program, compiler version and options. The session layer attaches revision and request IDs. The reference runner executes the emitted instructions. A future development runner may coordinate retries outside the compiler. Neither an automated repair loop nor a catalog is required in this release.

**Build path.** Parse source → bind names → check types and effects → validate build mode → lower to instructions → run with explicit inputs. A failed stage returns its diagnostics and cannot issue a successful artifact for that request.

**Authority boundary.** The checker may report an invalid argument type. An advisor may suggest what the author meant. Only an explicit contract or a documented language rule can turn that suggestion into a requirement. An advisory model is optional and outside v0.0.1.

## 03 / First language profile

The earlier v0.1 text shown to Gemini was an exploratory sketch. This compiler profile has a separate version sequence. Unsupported constructs must produce a diagnostic. Silently ignoring a permission, effect, contract or operation is a compilation failure.

### Grammar

```ebnf
module   = function { function } ;
function = "fn" id "(" id ":" type ")" "->" type "=" body ;
type     = "i32" | "[" "i32" "]" | "Duration" "<" unit ">" ;
unit     = "s" | "ms" | "us" ;
body     = expr | "?" id ;
expr     = sum { "|>" stage } ;
stage    = "filter" "(" id "=>" sum ">" sum ")"
         | "map" "(" id "=>" sum ")" | "sum" ;
sum      = product { ("+" | "-") product } ;
product  = atom { "*" atom } ;
atom     = id | integer | "(" expr ")" ;
```

Identifiers start with an ASCII letter or underscore and continue with ASCII letters, digits or underscores. Grammar words are reserved except s, ms and us. Those three spellings denote units only inside Duration angle brackets and are ordinary identifiers elsewhere. Integers are unsigned decimal source literals from 0 through 2147483647. Negative results can be written as subtraction. Inputs may contain any signed 32-bit value. Whitespace separates tokens and carries no meaning. Use longest token match. Consume the entire module. Comments, calls, imports, implicit conversions and extra syntax are outside this profile.

**Diagnostic recovery.** After a pipeline operator, recognize an identifier other than a legal stage name as an unresolved stage in the draft. Emit `UNKNOWN_STAGE` over that identifier and use the spelling rule in §04. Recovery never grants validity. Withhold lowering until the draft passes rechecking.

### Semantics

- Each function has one input. The host supplies it by function name and declared type. Function names and hole labels are unique within their respective module namespaces. A lambda binds one element for its own stage only. Reject shadowing of any active binding, including the function parameter and enclosing lambda parameters. Separate stages may reuse a name once its prior scope has ended.
- Values are pure and immutable. There is no external I/O, ambient authority, shared mutation or user-controlled memory address. A checked arithmetic failure is an observable result. Resource exhaustion must not be reported as a valid value.
- Arithmetic operands must be `i32`. Evaluate left to right within each precedence level, multiplication before addition and subtraction. Check every intermediate result against −2147483648 through 2147483647. Return `OVERFLOW` at the offending operation. Never wrap.
- Pipelines evaluate left to right. Each stage completes before the next. Filter compares two integers and retains matching elements in input order. Map yields one integer per element. Both consume and return `[i32]`. Sum consumes `[i32]` and adds from zero in order, producing `i32`. Empty sum is zero. A stage after a scalar is invalid.
- A duration is a signed 32-bit count with an exact unit tag. Only same-unit pass-through is in scope. Seconds and milliseconds share a dimension but have distinct representation types. No implicit relabeling. Arithmetic and migration on durations are deferred.
- The body must match its declared result exactly. A whole-body hole such as `?H001` inherits the parameter, result type and pure effect boundary. It has no fabricated value. A missing name is an error until an author explicitly chooses a hole.
- Reference execution is sequential and exact. Optimization may not change the result or which failure occurs first. For A03 also check `[46340, 46340, 46341]`. The canonical failure is multiplication at the third element even though interleaving the stages would overflow the sum at the second. Sequential execution suffices. Future fusion of pure pipelines may replay the reference path on failure to recover the canonical location. Never replay external effects. Fusion, parallel schedules and floating-point arithmetic are outside this release.

### Small state transition

```nick
fn tick(count: i32) -> i32 = count + 1
fn elapsed(t: Duration<ms>) -> Duration<ms> = t
fn pending(count: i32) -> i32 = ?H001
```

The caller holds state. Feeding the output of `tick` back twice from 7 produces 9. No hidden state machine is required. Run this module in development mode while the hole remains open.

## 04 / Snapshots and agent protocol

**Snapshot.** A session starts at revision 0. Each accepted module or edit advances the revision once. An invalid submission stays in a separate draft with a unique draft ID. A valid snapshot remains accessible even if a later draft fails. Only a successful build of the requested revision may be returned as current.

**Graph.** Record a logical definition ID, local expression IDs, operation, type or unresolved status, ordered operands, binding edges and source spans. Keep logical definition IDs across body edits. A new body may replace local IDs. Separate display metadata from meaning. A deterministic serialization must preserve binding, stage order, types, units and hole labels. Printing and reparsing a valid graph must preserve its meaning, allowing fresh local IDs and different whitespace.

**Requests.** A local API or command interface is sufficient. The transport supplies session, draft or snapshot identity and expected base revision. Short commands inherit that envelope. Reject missing, foreign or stale references. Examples below use illustrative IDs.

| Command | Required result |
|---|---|
| `inspect generated_source` | Read-only rendering of the selected graph. Label a draft explicitly. |
| `query unresolved` | Open holes, expected types, available inputs and blockers. |
| `explain E001` | Exact location, failed rule, actual and expected forms, repair choices and assumptions. |
| `apply R001` | Apply the referenced candidate to its originating draft, recheck, then publish only on success. |
| `defer H001` | Leave the hole open. No change in release eligibility. |
| `resolve H001 count + 1` | Parse the replacement in the hole’s scope and recheck before publication. |
| `plan verification` | List applicable checks, missing evidence and blockers. This operation runs no tests. |

A repair is an offered edit. Acceptance authorizes that edit only. A batch of repair IDs is atomic. Reject conflicting replacements. Rechecking the full module is acceptable here. A failed transaction must leave the published graph and its evidence unchanged.

**Minimal diagnostic record.** Return an occurrence ID, stable rule code, base revision, draft ID, target path, source span, origin, severity, expected form, actual form and permitted repair IDs. Spans are zero-based, half-open UTF-8 byte offsets. Sort by starting offset then rule code. Repair records include the replacement, affected node, prerequisites and known costs or `unknown`. A suggested spelling is never proof of intent.

**Example exchange.** Replace the last stage in the opening function with `summ`. This illustrative response assumes a unique one-character correction among valid stage names.

```json
{
  "base": 0, "draft": "D1", "status": "blocked",
  "diagnostics": [{
    "id": "E001", "code": "UNKNOWN_STAGE", "origin": "derived",
    "target": "compute/stage/3", "span": [82, 86], "severity": "error",
    "expected": ["filter", "map", "sum"], "actual": "summ",
    "repairs": ["R001"]
  }],
  "repairs": [{
    "id": "R001", "target": "compute/stage/3", "replace": "sum",
    "requires": "D1@0", "cost": "one token replacement",
    "origin": "derived", "intent_confirmed": false
  }]
}
```

For this profile, offer a spelling repair only for a unique stage name one insertion, deletion or substitution away. A tie offers no automatic choice. Stage numbers are one-based. Applying `R001` in this example checks the corrected program and publishes revision 1. Replaying it against revision 1 must fail as stale. Never infer that `avg` means `mean` from edit distance.

**Transport economy.** Send the schema once per compatible session. Subsequent replies may carry only deltas with base and resulting revisions. A missing base requires a fresh snapshot. Always surface changed blockers, units, contracts and safety conditions. Keep full explanations available on request.

## 05 / Trust, builds and evidence

Keep two independent records. **Origin** says who supplied a rule. **Evidence** says what has been established about it.

| Origin | Meaning | Example |
|---|---|---|
| Declared | An authorized author supplied or explicitly accepted a requirement. | A duration must be expressed in milliseconds. |
| Derived | A named, reproducible rule follows from recorded facts. | A seconds value does not match a millisecond return type. |
| Proposed | A model or advisor suggested an interpretation. | A variable named speed probably refers to vector magnitude. |

A derived fact retains its premises. Derivation cannot upgrade a proposed premise. Accepting a suggestion records who approved it and which revision it covers. Acceptance does not prove correctness.

- **Development.** An otherwise valid module may contain typed holes. Calling an unresolved function returns `UNRESOLVED_HOLE` and its label. Other functions can run.
- **Release.** Reject errors, unresolved reachable holes and unconfirmed proposals affecting public contracts. Every function is an exported entry in this profile. Return every known blocker. Passing the compiler gate means eligible to emit an artifact, with no implied test or proof claim.
- **Evidence.** Only the tool that performed a check may record its result. Store subject revision, kind, outcome, tool version, relevant dependencies and conditions. Include input, seed, hardware and numerical policy when applicable. An author may record an assumption. Tests, measurements and proofs are distinct. Preserve failures. Staleness is a validity flag on an existing record.
- **Invalidation.** A changed dependency or relevant condition makes affected evidence stale. Invalidating all results for a changed module is permitted in v0.0.1. Planning checks, displaying code and deferring a hole create no positive evidence. Show zero counts when no checks ran.

## 06 / Compiler acceptance cases

These are expected outcomes, not recorded results. Use the actual parser, checker, instruction stream and runner. A transcript, model judgment or hard-coded fixture response cannot satisfy a case.

| ID | Input or action | Required observation |
|---|---|---|
| A01 | Compile the opening function, then run on `[-4,0,2,3]`, `[]`, `[-1,0]` | Results 13, 0, 0 from the same artifact. |
| A02 | Change the map body to `x + 1` and rename the function | First input now yields 7. |
| A03 | Original function on `[46341]` and on `[46340,46340]` | First fails at multiplication, second at sum. |
| A04 | Original function on `[-2147483648,1]` | Returns 1. Filtering precedes squaring. |
| A05 | Run `tick` twice from 7, then once from 2147483647 | Returns 9 after two calls. Last call reports overflow. |
| A06 | Change only the return unit of `elapsed` to seconds | Unit mismatch. No implicit conversion or executable for that request. |
| A07 | Use `summ`, inspect the diagnostic, apply the offered repair, then replay | First edit succeeds. Replay fails stale with no mutation. |
| A08 | Submit a map after sum, an unbound name and an unsupported permission separately | Type, name and unsupported-syntax failures respectively. No silent fallback. |
| A09 | Build the three-function module in both modes and invoke `pending` in development | Release blocked by H001. Development returns an unresolved result for that call. |
| A10 | Defer H001, try an invalid resolution such as `count \|> sum`, then resolve with `count + 1` | First two preserve the hole. Last clears it. Release succeeds if no other blockers remain. |
| A11 | Print, reparse and recompile a valid snapshot twice with unchanged options | Equivalent typed graph and identical instruction content, excluding session metadata. |
| A12 | Plan verification before running tests, run a test, then edit the tested body | Zero test results initially. Actual result retained and marked stale after edit. |
| A13 | Submit two replacements of the same node in one transaction | Conflict reported. No partial publication. |

**Completion evidence.** A future claim of conformance must identify the compiler revision, reproducible build and test commands, actual outcomes by case and any deviations. A failed or unrun case stays visible. This contract imposes no performance threshold on v0.0.1.

---

## 07 / Full architecture beyond the first compiler

This section defines the intended boundaries for later design. It does not schedule or authorize development.

### Representation and coordination

The durable store separates stable logical IDs from immutable revision hashes. Hash a versioned canonical encoding of semantic content, including ordered operands, normalized bindings, units, effects, permissions, contracts and referenced dependency revisions. Keep layout, comments, display aliases, timestamps and evidence outside the semantic hash. Public linkage names remain semantic. Cyclic definitions require a specified group encoding before supporting recursion.

Every editable projection must round-trip without semantic loss. A partial or lossy projection is read-only. Review changes in a common graph diff. Keep deterministic text serialization for Git. Model-specific views must earn their maintenance cost through measured improvement.

Each edit tracks the revision of every contract read and written. Include transitively relied-on invariants. If one edit writes a contract another read or wrote, serialize and recheck against the new snapshot. Validate shared invariants at commit even when edits touch different definitions. Unknown external effects limit what a clean merge can guarantee.

A context request returns relevant signatures, contracts, effects, assumptions and selected bodies. Report coverage, known omissions and unknown boundaries such as dynamic calls, external code, configuration and I/O. An empty recorded dependency set cannot establish that every real-world dependency is known.

### Language and migrations

The intended language extends the core with explicit effects and capabilities at boundaries, local inference, mutable values, regions, explicit sharing, structured errors, dimensional quantities, bounded iteration, state machines and collective operations. Preserve explicit sequential control where order matters. Define semantics before admitting any new syntax.

A migration declares its scope, old and new forms, preservation obligations and external boundaries. Apply mechanically established transformations against a snapshot. Leave judgment calls as typed holes or explicit blockers. Report affected contracts, adapters and evidence. Publish the change atomically after the relevant checks pass.

**Worked migration.** A switch from seconds to integer milliseconds must distinguish 2 seconds, which maps exactly to 2000 ticks, from 0.0005 seconds, which would need half a tick. If the source can represent that fraction, preserving it requires a finer representation or a recorded policy decision. Check range separately. An external interface expecting seconds keeps its wire format through a checked adapter or blocks the migration.

### Execution and numerical guarantees

Permissions bound the legal implementation set. Objectives such as latency, throughput, energy or memory choose within that set. Always retain a reference schedule. Record compiler version, target profile, workload, numerical policy and validation conditions with each alternative. Reject semantic regressions. Assess timing regressions against a predefined noise threshold over repeated measurements.

The intended lowering path preserves pipeline structure until legal fusion and specialization decisions have been made. CPU, SIMD and heterogeneous schedules are research targets. LLVM and MLIR remain candidates. No backend, device or automatic scheduling claim is implied.

### Development automation and authority

A separate deterministic runner may regenerate derived output, format without semantic change and rerun affected checks within a fixed budget. Offer spelling repairs and conversions by reference. Changing behavior, units, public contracts or test expectations requires explicit authority. Never silently relax a failing requirement. External components expose only declared interfaces and effects. Treat unverified guarantees as assumptions and forbid transformations across opaque boundaries without established laws.

Track progress by phase reached, remaining obligations and visited program states. More errors after a successful parse can represent progress. Stop on exhaustion, cycles, lack of progress or missing authority. Preserve the last valid snapshot. An explicit deferral can leave verification pending after an edit. Record which earlier decision a revised proposal supersedes without upgrading its authority. A checkpoint request is not evidence of persistence.

Decision prompts, policy inheritance, catalog search, automatic composition and Firefox migration remain research topics. The second Gemini pilot used a broader experimental sketch. Its commands and data types do not extend the first compiler.

## 08 / Lessons preserved from the Gemini pilot

| Observation | Contract consequence |
|---|---|
| Gemini selected repairs by ID and left the sensor rule open. | Keep terse commands, explicit deferral and a query for unresolved work. Check whether agents also act when information is sufficient. |
| The simulated compiler knew the English task. | Keep intent proposals separate from deterministic findings. Include advisor costs in measurements. |
| Vector clamping was underspecified. | Specify whether bounds apply to each component or total magnitude and whether stored velocity changes. A component bound of 10 permits a vector of length about 17.32. |
| The displayed correction divided only when speed exceeded a nonnegative limit. | Zero speed skips that branch. Future strict bounds still need a defined norm, overflow handling, rounding policy and postcondition verification. |
| Celsius averaging exposed an operator gap. | A normalized mean of absolute temperatures is meaningful. Define its affine semantics, empty-input behavior and rounding separately from unrestricted addition. |
| The compiler simulation reported acceptance without execution. | Verification status must come from tools. The simulated transcript is design input only. |

## 09 / Evaluation contract for future research

**Primary question.** At a fixed correctness target, does NICK reduce the total cost of delivering a verified change? Report results separately for the language, representation and environment. A tooling benefit remains useful even if a new language adds no measurable benefit.

1. **Onboarding.** Compare zero, three, eight and fifteen demonstrations. Record specification size, cold and cached prompt cost, model identity, quantization, context budget and truncation. Report the smallest tested onboarding budget that reaches a predefined success target. Report when none does.
2. **Authoring.** Count every model’s input and output, including tool responses, rereads, retries and advisory reasoning. Record time and energy separately. Report task success at fixed budget, median and 90th percentile cost, failure count and total cost across all attempts per verified success. A run with no successes has no finite cost per success.
3. **Verification.** Use hidden tests and independent grading. Measure incorrect repairs, escaped defects, correction cost, unnecessary deferrals, unsafe guesses and how often extra context was needed. Separate time spent checking from time spent generating.
4. **Execution.** Compare identical workloads under equivalent numerical and safety permissions. Measure latency, throughput, peak memory and energy independently of authoring cost. Record measurement scope and uncertainty.
5. **Controls.** Give Python, TypeScript and Rust comparable libraries, diagnostics and context access wherever possible. Compare recommended versus unranked repairs. Hold models, budgets and stopping rules fixed. Isolate graph storage, syntax and structured edits one at a time. Include unfamiliar numerical and stateful tasks, migrations and repeated maintenance. Never count onboarding examples as held-out tasks.
6. **Decision.** Freeze hardware, models, task weights, repetitions, success targets and decision thresholds before gathering results. For small-model amplification, compare improvement against each model’s own baseline. Report layer-specific gains and losses. No pilot estimate is a performance promise.

**Accounting.** Divide all measured costs for a workload, including failed attempts, by the number of independently verified successes. Count each cost once. Separate cached input, uncached input, output and any separately metered reasoning. Include deterministic compute, verification and the allocated share of one-time infrastructure and onboarding costs. State the reuse count. Report tokens, time, energy and money separately. Track correct action on complete requirements as well as appropriate deferral on missing ones.

## 10 / Decision record

**Retained from the roundtable.** One typed program with multiple views, checked changes, provenance, explicit incompleteness, evidence tied to conditions, separate scheduling and two-way cost accounting.

**Locked scope.** One pure integer profile, tagged durations, whole-body holes, an in-memory snapshot store and a portable instruction runner make the first compiler testable without model services or a native backend. Acceptance is limited to the profile and A01–A13 above. Record deviations explicitly. Do not modify the contract to fit the implementation.

**Open beyond v0.0.1.** Floating-point error budgets, ownership across modules, external adapters, durable graph format, parallel scheduling, additional projections, tokenizer experiments and benchmark targets remain undecided.

**Basis.** Nick’s original design brief, Claude’s NICK roundtable through section 19, Astra’s responses and the two manually relayed Gemini pilots of 29 December 2026. The first implementation has one decisive test. Disconnect every model and the compiler must still produce the same answers.

