# Development log

## 2026-10-17 — P0 implementation and review

### Scope and source of truth

- Authoritative specification: [PRD V1.2](docs/PRD_V1.2.md), all 155 lines reviewed. V1.1 was not used.
- Deliver a local, simulated wealth CLI and portable Skill instructions. Real currency codes are units only; no real funds, integrations, payments or credentials.
- Work occurred in the provided cloud workspace. No user desktop, saved coding environment, live financial service, paid resource or public repository was used.
- Preserve owner confirmation for licensing, publishing and any future schedule activation.

### Phase A — decisions

- Python 3.11+ target; standard library only, tested with Python 3.12.14 on Linux.
- Single account per explicitly selected data directory; default directory is repository-local `data/`, with a recommendation to use a private directory outside Git.
- Amounts are Decimal internally and canonical decimal strings in JSON. Plain notation only, at most 24 integer digits. Explicit amounts must exactly fit currency minor units.
- USD/CNY/EUR/GBP use two decimal places; JPY uses zero. Unspecified opening balance 12.50 is rounded HALF_UP to 13 for JPY, while explicitly supplied fractional JPY amounts are rejected.
- Immutable base currency; independent display preference. DEMO-only local FX includes source/date and falls back to the authoritative base balance on any invalid/missing snapshot.
- Default timezone UTC; non-UTC account zones need system IANA timezone data. Transactions use UTC `Z` timestamps. Reports select transactions by the account-local calendar date and separate initial funding from daily credits.
- P1 automation is intentionally deferred: a host has not been selected or verified. Informational status/guidance does not install or enable anything.

### Phase B — completed implementation

- `src/bank.py`: argparse CLI for init, balance, topup, payday, history, display currency, daily report, confirmed reset and informational scheduling.
- `src/currencies.py`: exact monetary validation/formatting and strictly labeled, dated DEMO display FX.
- `src/ledger.py`: schema and complete balance-chain validation, UTC IDs/source audit records, bounded files, process locking, fsynced temporary writes and atomic replacement.
- `src/report.py`: timezone-aware current/historical daily reports, daily credit change, separately listed initial funding and fictional advice.
- Initialization never overwrites an existing ledger. Damaged ledgers fail closed, including reset. Confirmed reset writes a private archive before removing the active account.
- Advisory locking uses POSIX flock or the Windows msvcrt branch; the Windows branch is implemented but not yet exercised. Ledger/lock/archive files are mode 0600 on tested POSIX storage.
- Errors after replacement distinguish uncertain durability and advise checking history before any manual retry. Manual credits are intentionally not idempotent: each explicit invocation is a new credit.

### Phase D — documentation and validation

- README, portable SKILL.md, three runnable scenarios, terminal report example, configuration/FX reference, pending MIT draft, change log, P1 design and acceptance mapping are included.
- Synthetic fixtures only. `.gitignore` excludes local ledgers, archives, settings, credential-shaped files, tokens, environments and temporary output. It does not replace manual review of tracked files.
- `python3 -m unittest discover -s tests -v`: **65 tests passed**, 0 failures, 0 skips on Linux Python 3.12.14. The suite includes 36 CLI cases, 12 storage cases and 17 independent acceptance cases.
- `python3 -m compileall -q src tests`: syntax compilation passed.
- Skill package structure/frontmatter validation passed. This is not a host installation test.
- Independent test coverage includes 8 simultaneous initializations (one winner), 20 simultaneous top-ups (no lost updates), all five currencies, exact large/small decimal sums, minor-unit/range/non-finite rejection, restart persistence, date/timezone boundaries, reset preservation, duplicate JSON keys and corrupt audit chains.
- The retained acceptance suite adds 110 mixed concurrent CLI commands, all 25 base/display currency pairs, negative-offset local midnight, repeated DST hours and a subprocess malformed-FX-after-credit regression.
- Failure-injection coverage includes file fsync failure, atomic replacement failure, post-replace directory-sync uncertainty, reset archive sync failure, lock timeout, symbolic-link refusal and POSIX private file modes.
- Independent review found a malformed deeply nested FX JSON could raise RecursionError instead of falling back. Fixed and regression-tested. Also exercised init → display EUR → credit → balance with that malformed snapshot: one credit only, final USD 22.50, base balance displayed without a traceback.
- All three documented scenarios were executed: USD 1,512.50 / daily change 1,500.00; JPY 1,513 with fractional credit rejected; missing/disabled FX retained USD 12.50. Confirmed reset preserved the original archive.

### Boundaries and outstanding work

- No GitHub repository creation, remote push, public release, dependency download or schedule activation performed.
- MIT remains a proposal, not an adopted license. Owner confirmation and copyright attribution are still required before using the draft as LICENSE.
- P1 enabling/disabling, daily idempotency, auto-credit rule enforcement and notifications remain unimplemented. Their acceptance gates are in [P1_PLAN.md](docs/P1_PLAN.md).
- Target Agent host installation, Python 3.11 execution, macOS/Windows execution, other filesystems and real power-loss behavior were not tested.
- Limits: local cooperative-process design, unencrypted JSON, 16 MiB maximum ledger, no migration/import/restore command, no cryptographic tamper proof. Use a trusted private directory and backup the ledger.

### Next-start checkpoint

1. Start with `README.md`, this log and `docs/ACCEPTANCE.md`; inspect `git status` and `git log -1`.
2. Run `python3 -m unittest discover -s tests -v` before changes. Use temporary synthetic accounts, never personal ledgers.
3. Select and verify the first Agent host; test installing the full Skill directory without claiming compatibility before an actual test.
4. Obtain owner decisions on MIT/copyright and any GitHub destination/visibility before creating, pushing or publishing a remote repository.
5. If P1 is requested, begin with the persisted consent/rule schema and atomic idempotency keys in `docs/P1_PLAN.md`; do not install an OS schedule or enable credits while designing it.

### Git and handoff

The deliverable is prepared as a local Git repository on `main`, with a reviewable source ZIP and a Git bundle for restoring commit history. The final handoff identifies the verified commit and clean/dirty state. No remote is required to run the project. Bundle restoration: `git clone auto-rich-skill.bundle auto-rich-skill`.

### Final handoff validation

- Local repository reviewed: `main`, clean worktree, no remote. Only 24 source/documentation/test files are tracked; `data/` contains only `.gitkeep`. Runtime ledgers, archives, local configuration and credential/token-shaped files are ignored. No common secret patterns were found in tracked content.
- Source ZIP extracted into a fresh temporary directory and all 65 tests passed again. Git bundle integrity verified; cloning it restored the expected commit and a clean worktree. Restored CLI initialization and a CNY 0.01 top-up produced the exact CNY 12.51 balance.
- Archive contains source, documentation, tests, this log, the local Git bundle and Chinese handoff instructions; it excludes `.git`, private runtime data and Python caches.
- These packaging checks were performed before this final documentation-only log update; the rebuilt final package is checked again during handoff.
