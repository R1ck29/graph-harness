# Session conformance

The graph records tasks. It cannot record that a session ignored the protocol,
because a session that never runs `graphctl` never touches the graph. The
absence of a record is indistinguishable from a quiet day. This describes what
closes that gap.

For a non-technical explanation of the whole repository, see
[how-it-works.md](how-it-works.md).

## What is recorded

Client hooks append one bounded JSON line per boundary to
`<install root>/journal/YYYY-MM.jsonl`. `graphctl` appends one line per
successful state change.

| Event | Source | Carries |
| --- | --- | --- |
| `session_open` | `SessionStart` | client, session, repository, snapshot |
| `turn_end` | `Stop` | client, session, repository, snapshot |
| `session_close` | `SessionEnd` | client, session, repository, snapshot |
| `graph_transition` | `graphctl`, after a handler succeeds | command, node, resulting status, actor |
| `bypass_reported` | `SessionStart`, when it reports | the session it named |
| `edit` | `PostToolUse`, on an editing tool | client, session, repository, tool name, hashed path |

An `edit` record carries `path_id`, the first twelve hexadecimal characters of
the HMAC-SHA-256 of the path relative to the repository. The per-install key is
stored privately in `path-id.key`. **The path itself is never recorded.** A
path is content enough — a filename can name a customer — and the keyed hash
still counts how many distinct files a session touched.
One successful Codex `apply_patch` can name several files. It produces one
hashed path per file and a shared hashed `call_id`, so the report counts the
files separately and the editing tool invocation once. The patch text and
unhashed paths are never journaled.

No file contents, prompt, or transcript is recorded. A record is capped at
`MAX_JOURNAL_LINE_BYTES`; an over-long one sheds its variable fields rather
than being lost, and keeps the identity that says which session it came from.

Retention is bounded to `MAX_JOURNAL_MONTHS` whole months.
`graphctl conformance --prune` removes what is older; only `YYYY-MM.jsonl`
names count, so anything else left in the directory neither consumes the
budget nor is read as history.

Writing never raises into a caller. A `graphctl` command, a session start and a
session stop all behave identically whether the journal is writable or not.

## The signal

A session changed code when it produced an **`edit` record**. That is the whole
rule.

An edit record names the session whose agent invoked an editing tool. Nothing
else here can name anybody: a working-tree comparison says a tree moved and can
never say who moved it. Six rounds of independent review were spent trying to
recover the missing half by inference, and each round found another git command
that moves a tree with nobody authoring anything — `git pull`, a conflicted
merge, `git stash pop`, a submodule update, `git apply`, discarding dirt — and
each fix for one exposed the next. The inference is gone.

The working tree is still snapshotted and still reported, as context beside the
verdict: `tree_changed`, `tree_files` and `tree_lines`. A tree difference,
a `HEAD` move included, is **context and never evidence**: no verdict and no
warning depends on any of them, and a test asserts that by recomputing every
verdict with the snapshots stripped out and comparing.

The snapshot digest covers the porcelain status, the staged and unstaged diffs,
and the contents of untracked files up to `MAX_UNTRACKED_BYTES`. Status is read
in its NUL-separated form, because git's default `core.quotepath` escapes any
path holding non-ASCII bytes and a parser reading the newline form resolves an
escape string that names no file — which once made edits to files with Japanese
names invisible.

Size is counted from edit records too — distinct files, and the number of
editing tool calls — so nothing a git command does to the tree can push a
session over `WARN_MIN_FILES` or `WARN_MIN_EDITS`.

## What this costs: the shell blind spot

**A session that edits only through the shell is not reported.** `sed`, a
heredoc, a script: none produces an edit record, so none can be attributed.

Such a session is recorded as `unattributed` rather than `read_only`. The
distinction is the point. `read_only` claims the session changed nothing;
`unattributed` says only that nothing here can say who changed what, which is
the truth. Sessions recorded before the edit hook existed read as
`unattributed` for the same reason, and `graphctl doctor` reports
`edit_hook_last_seen` so a client with no edit hook installed is visible rather
than silently unattributed.

The obvious remedy is another direct signal rather than another inference: a
`Bash` `PostToolUse` event saying that this session's agent ran a shell
command. **That was built, reviewed, and removed.** It is not here, and the
reason it is not is worth writing down, because the design reads as sound
until it is driven end to end.

A shell record carries no path — deliberately, since the command text is the
one thing that must never reach the journal. So the record can say a
write-shaped command ran, and the tree can say something changed, but nothing
connects the two. Pairing them credits the session with whatever moved the
tree in that turn. Driven end to end, an agent running `mkdir -p` on a
directory *outside* the repository, while a colleague saved two files from
another terminal, was reported as a bypass of two files — having written
nothing inside the project at all. A conflicted `git pull`, a `git stash pop`
or a `git apply` each supply the same false movement.

Classifying the command's shape does not rescue it. Deciding whether a
command writes means parsing shell text, and a classifier that errs towards
accusation is worse than no signal: `grep` for an arrow, `rg` for a fat
arrow, and `jq` with a `>` in its filter all look like redirections, and
`git commit -am "a; b"` splits into a segment that escapes the git exclusion.

Closing this gap needs a signal that says *which* path a command touched —
hashed paths the command names, checked against the tree delta, or a snapshot
around each call rather than each turn. Anything weaker is the correlation
that failed here.

## Repository identity

Records about one session are written by four separate processes. They are
matched by a single string, so every producer derives the same value: the
repository's top level, then resolved. The boundary hooks and `graphctl` ask
git for it; the edit hook walks up for `.git` instead, because it runs after
every editing tool call and a subprocess there is paid hundreds of times in a
session. Both name the same directory, a linked worktree and a submodule
included, since each marks its top level with a `.git` that exists. The top
level matters because the
hooks start from the project directory while `graphctl` starts from wherever it
was run; resolution matters because a project reached through a symlink — the
normal case under `/tmp` and `/var` on macOS — otherwise yields two names for
one directory.

## Verdicts

`graphctl conformance` folds the records into one verdict per session.

| Verdict | Condition |
| --- | --- |
| `conformant` | produced edit records, and a `graphctl` run fell inside its window |
| `bypass` | produced edit records, and none did |
| `unattributed` | no edit records, so nothing says who changed what; excluded from the rate |
| `incomplete` | opened, never ended |
| `unobserved` | no opening record |
| `bypass_suspected` | a Codex store row with no hook observation; its window is a row lifetime rather than a run |

Each verdict carries `confidence`, `changed_files` and `edits`, and two
fields about time. The tree context is there only for a session that was
observed from end to end: an `unobserved`, `incomplete` or Codex verdict
carries no `tree_changed`, `tree_files` or `tree_lines` at all, because
nothing was compared. `bounds` says where the verdict's
`started_at` and `ended_at` came from: `observed` when they came from the
hooks' own records, `thread_lifetime` when they came from Codex's store, where
the second value is when the thread row was last written rather than when the
session ended. `observed` says the source, not that both ends were seen — an
`incomplete` or `unobserved` verdict is hook-sourced and still missing one or
both, which `contested` handles by requiring both ends before comparing
anything. `contested` is set when another session in the
same repository overlapped it, and only `observed` windows take part — a
Codex row's lifetime can run to weeks, and letting one contest anything told a
session that had followed the protocol its work might belong to something
else. The rate counts only `conformant` and `bypass`: a session nothing can
attribute says nothing about whether the protocol was followed.

`changed_files` is the number of distinct `path_id` values the session recorded
inside the repository and `edits` is how many editing tool calls it made there;
`outside_edits` counts the rest. Both come from edit records
alone, so committing the work afterwards, or a dirty tree inherited from
before, cannot move either number.

No recorded `HEAD` is passed to git as an argument, because no recorded `HEAD`
is used at all. The journal is forgeable by anyone who can write the user's
home, and not consuming a forgeable value is a stronger guarantee than
validating it.

## Attribution

A `graphctl` run carrying the session identifier counts for that session from
its start onward, including when the record was flushed after its close. A run
without an identifier counts when its journal position falls strictly inside
the session's window. The latter covers a plain terminal or script. An
identifier accidentally left in a later shell can make a past session appear
to have used the graph; that case favors silence over a false accusation.

Positions are used rather than timestamps throughout. Timestamps carry one
second of precision, and a record can be missing one entirely.

## Reporting

The session-start hook reports the newest finished session that skipped the
graph, once. It is reported at the *next* start rather than at the end of the
offending session because `SessionEnd` runs on a short shared budget, its exit
code is ignored, and it does not run at all when the process is killed.

Three rules keep the report worth reading:

- Only sessions that edited at least `WARN_MIN_FILES` distinct files, or made
  at least `WARN_MIN_EDITS` editing tool calls, are mentioned. Everything is
  recorded; a harness that objects to a one-line fix teaches people to ignore
  it. Both counts come from edit records, so nothing a git command did to the
  tree can push a session over either.
- A report is recorded as made, and never repeated. Deciding that from
  timestamps was tried and failed in three separate ways.
- The scan walks past sessions not worth reporting, so one trivial session
  cannot bury a real bypass, but stops at the first session that used the graph
  and after `MAX_CANDIDATES` sessions. What is older belongs to
  `graphctl conformance`, which is built to show a history.

Deciding and recording happen under one lock, and nothing is printed unless the
record was written: saying it while failing to record it would repeat forever.

## What it is not

It is not an audit trail and must not be described as one. Anyone who can write
the user's home can forge, alter, or delete any of it — the same limit
`docs/security.md` states for executor and reviewer identities.

It cannot judge whether work was trivial. It reports size and leaves that
judgement to a person; `--min-files` exists for filtering.

It says nothing about a session it cannot attribute. A session with no edit
records is `unattributed`, never `read_only`: the first says nothing here can
tell who changed what, the second would claim nothing changed.

## Reading back what the protocol was worth

`graphctl effectiveness` folds every graph file it is given — the live one and
the archived rounds — into counts about the harness's own outcomes: nodes
verified, how many on the first attempt, an attempt histogram, budgets
exhausted, attempts granted, nodes superseded, and reviews passed, failed, or
marked uncertain. New graphs carry an immutable `graph_id`, and each review
carries a `review_id`, so an archive and its successor share one lineage while
separate attempts count separately. Legacy graphs without an ID remain readable
but are counted separately; `legacy_graphs_without_id` reports how many cannot
be safely matched to an archive. A repeated objective title does not prove a
shared lineage.

The figure it exists for is `failed_despite_test_evidence`: reviews that
rejected a node whose executor had already submitted evidence of kind `test`.
Those are defects an independent reviewer found that a green suite had not.

Three limits on reading it, all real:

- `share_of_failures_with_test_evidence` is that count over *review failures*,
  not over defects. Misses are structurally unobservable — nothing records a
  defect that review also failed to find — so it can never mean "review
  catches everything", however close to one it sits. It is named for what it
  measures rather than for what a reader would like it to mean.
- `kind` is validated only as a non-empty string. "Test evidence" is the
  executor's own assertion, not a verified green run.
- The counts are only as complete as the graph files handed to them. A round
  abandoned without its archive kept, or an archive not passed on the command
  line, is simply absent; `graphs_read` says how many were folded in, and
  `unreadable` names every path that was passed and refused, each with the
  reason it was refused. The two together always account for every path
  given, so a thin report cannot be mistaken for a complete one, and the
  reason says whether to fix the file or point somewhere else.

  The reasons, which are every reason the loader can give:

  ```refusals
  symlink
  outside_workspace
  not_a_regular_file
  too_large
  unreadable
  malformed
  ```

It reads and writes nothing. Each identified node is counted once however many
archives in its lineage contain it, and **every distinct review is kept**: a node re-created by a
rebuild without its history would otherwise drop a recorded failure from the
count, which is the same laundering by rebuild that `core/protocol.md` says the
escape hatches exist to prevent. Where two archives disagree about a node, the
record that reached a finished status wins, because a round abandoned mid-flight
leaves nodes frozen at `running` with a higher attempt count than the successor
that verified them.

## Checking which assertion is doing the work

A green suite does not say which of its assertions is load-bearing. Three
defects here were guards that looked load-bearing and were not: `O_NOFOLLOW`
in the journal reader, the `ValueError` arm that answers an embedded NUL, and
the type check that refuses a JSON array. Each could be deleted with every
test still passing, so each could be reverted by accident and nothing would
object.

```
python scripts/mutation_audit.py --fast
```

The audit copies the repository, disables one guard in the copy, runs the
tests there, and subtracts a measured baseline so a pre-existing failure is
never read as a mutation being caught. It reports which test objected, and
names any guard that no longer has one. It refuses to run at all if its
target resolves inside the working tree — an in-place version of it had a
mutation captured by a filesystem snapshot and restored into the repository
as though it were real source.

It also refuses to run when a declared mutation no longer matches its source,
rather than skipping that guard: a rename would otherwise turn a check into
silence. A cheap version of the same check runs in the ordinary suite, so a
rename is caught without waiting for the audit.

Cost, measured on an eight-core laptop: `--fast` runs each guard against its
own test module and takes about a minute for eighteen guards. Without
`--fast` each guard runs the whole suite, which is roughly a minute per
guard. `--only SUBSTRING` audits one guard, in a few seconds. It is a tool to
reach for when changing a guard, not a gate on every push.

Every guard it audits is pinned by a named test. Two were once declared
unreachable from a POSIX test — the lock's Windows access-denied retry and
the UTF-8 decoding of git output — and both claims were wrong. POSIX raises
`PermissionError` from an exclusive create whenever the *parent* is not
writable, which a test arranges with `chmod`; and a POSIX locale is only
UTF-8 by default, while a test controls the environment of any subprocess it
spawns. A reviewer wrote both tests to make the point.

A guard is credited only when the objecting test carries its name **and**
sits in the module the guard declared, and a guard that names a test must
declare a module — a guard without one is refused rather than credited on the
name alone. The method is read from the bare half of
unittest's failure line and the module from the parenthesised id, because
which half carries the method depends on the interpreter: before 3.11 the id
is `tests.test_mod.Case`, after it `tests.test_mod.Case.test_x`. Taking the
method off the end of the id therefore compared the *class* name on 3.10 —
the project's own minimum — and no guard could match at all. Comparing the
method name alone is comparing a bare name, and two modules may share one, so
a guard could read as pinned while its author believed the other same-named
test did the work. A reviewer built
that collision twice — once with the name defined, once with it merely bound,
so a source scan could not see it — and the audit credited it both times.

The audit also refuses a declared name that does not resolve to exactly one
test the loader collects: zero as well as many, since a stale name would
otherwise read as a guard that lost its cover rather than as an entry to
update. Names are counted from `unittest`'s own discovery rather than from
`def` lines in the source, which is what missed the bound one.

So a guard may still be declared uncovered, with its reason required on the
same line, but the audit now treats such a declaration as a claim under test:
if anything objects to the mutation, it says **declared uncovered, but
something objected** and exits non-zero. Without that it could not falsify
its own "unreachable" labels, which is exactly how the two false ones
survived.

## Checking the mechanism itself

`graphctl doctor` reports the journal's size and retained months, the last
observation per client, and the interpreter behind the installed hooks.

Liveness is read from recorded sessions, not simulated, and only session
boundaries count. A `graph_transition` proves `graphctl` ran, which a person can
do by hand with no hook installed, so counting it would report a client as
observed on exactly the evidence that says nothing about its hooks.
