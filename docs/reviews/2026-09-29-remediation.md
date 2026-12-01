# Repository audit remediation — 2026-09-29

This closes the actionable findings recorded in
`2026-09-17-repository-audit.md`. The original audit remains a dated snapshot.

## Result

- `graph_harness/` is the canonical Python implementation. `agent_harness/`
  remains as a small import compatibility layer, so existing integrations do
  not break. `graphctl`, the distribution name, user data directory and
  managed configuration markers remain stable. The old folder name is
  appropriate only for compatibility, not as the primary implementation name.
- The PC installer now detects drift in installed Python modules and console
  scripts, confines runtime commands to its owned venv, and installs the
  canonical skill payload. A real user-scoped reinstall finished with
  `installed harness is in sync`; imports from outside the checkout confirmed
  both package names resolve to the same implementation.
- Lock acquisition/cleanup and CLI graph selection are failure-safe. New graph
  and review identities make lineage and repeat reviews explicit, while old
  records remain readable with their ambiguity shown.
- Test workspaces and Codex SQLite reads are isolated from the developer's
  real state. Conformance reports prefer hook observations over a duplicate
  Codex-store fallback row for the same session.
- A trusted current Codex client was observed emitting boundaries and a direct
  `apply_patch` edit. The edit hook records only keyed path identifiers and a
  hashed call identifier. Arbitrary shell commands are not attributed as
  edits. Boundary payload free text is not stored. The private path-ID key is
  mode `0600` on POSIX, and a FIFO in its place is refused without blocking.

## Verification and remaining limits

The local gate passed 469 unittest cases (2 platform-specific skips), Black
and mypy on 52 source files, compileall, generated-adapter comparison, five
offline protocol evaluations and 44/44 fast mutation guards. Installer
`--check`, an outside-checkout import probe and an installed edit-hook probe
also passed. Every node received an independent PASS and `graphctl
completion-check` returned `{"complete": true}`. The verdicts are recorded in
`tasks/todo.md` and the local task graph.
After the reinstall, a disposable project was edited by the actual global
Codex CLI with explicit hook trust. All four expected boundary/edit events
were recorded, and `graphctl doctor` showed Codex edit-hook activity without
warnings.

Client hook trust is still controlled by the client. Shell-only edits remain
unattributed, and the journal is not a tamper-proof audit trail. Journal entries
created before keyed path IDs retain their earlier unkeyed IDs until pruning
or explicit deletion; the new key protects newly recorded edits. These are
documented behavior limits, not pending implementation items in this audit.

The preexisting unmanaged `ponytail` skill directories were preserved before
installation under
`~/.local/share/graph-engineering-agent-harness/backups/unmanaged-ponytail-1790164226297375000/`.
