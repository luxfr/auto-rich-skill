# Changelog

All balances, transactions, reports and demonstration quotes described here are **SIMULATED / 虚拟资产**.

## Unreleased: P0 MVP preparation

Based on PRD V1.2 dated 2026-10-17. This entry describes the local P0 scope; it is not a public release announcement, host-installation claim, or test-pass certificate. Consult the development log and actual test output for verification status.

### Delivery follow-up — 2026-10-17

- Restored the original P0 ZIP and complete Git bundle, verified source integrity, and reran all 65 tests plus syntax compilation successfully on Linux / Python 3.12.14 before and after the private source upload.
- Created the authorized private [luxfr/auto-rich-skill](https://github.com/luxfr/auto-rich-skill) repository and uploaded the complete P0 source through the GitHub API. Remote commit `b2719baf69bb25368e51863ced4c9cc0d80b4087` has the same 24-file tree as the original P0 archive.
- Updated delivery and acceptance documentation; local Agent-host installation is deferred at the user's request. Licensing and P1 automation remain unchanged.

### Added

- Python 3.11+ standard-library CLI for account initialization, balance, manual simulated top-ups/payday, transaction history, display currency and manual daily reports.
- Local JSON persistence with decimal-string amounts, immutable base currency, UTC audit timestamps, transaction IDs, sources, and before/after balances.
- USD, CNY, EUR, JPY and GBP precision rules; exact explicit amount validation and HALF_UP normalization of the default JPY opening amount.
- Dated DEMO FX provenance, optional local snapshot input, missing-rate fallback and an explicit no-FX option.
- Account-time-zone daily reporting with opening amounts separated from daily credits.
- Cross-process advisory locking and atomic ledger replacement.
- Explicitly confirmed reset that archives the previous ledger locally.
- Skill instructions, command documentation, three synthetic examples, a configuration reference, privacy ignores, and a P1 implementation plan.

### Deferred / pending approval

- Scheduler adapters, automatic simulated-credit rules, run idempotency and notifications are P1; no automation is enabled.
- Actual host installation and compatibility verification require a selected supported host.
- MIT license adoption, changing the repository to public, public releases and any uploads outside the authorized private repository require owner approval.

### Documentation verification

- Executed the three documented synthetic scenarios on Linux / Python 3.12.14, including the expected fractional-JPY rejection, missing-FX fallback, and confirmed reset archive.
- Generated `examples/daily-report.txt` through the CLI using a synthetic account.
- Validated the reference JSON, local documentation links, and scheduling status/guidance without an initialized ledger.
- Python 3.11, Windows, macOS and Agent-host installation are not verified by these checks. The full test suite is tracked separately in the development log.

### Boundaries

- No real accounts, credentials, payment systems, investments, wallets, or fund transfers.
- `config/example.json` is illustrative only and is not loaded by the CLI.
- Manual top-up and payday retries are separate transactions; automated idempotency is not claimed for them.
