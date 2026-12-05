# The TCG Bank

A Python backend over a Pokémon card business ledger (a Notion CSV export), with a Claude agent on top. It is a public portfolio piece; the owner's real ledger is private.

- Domain terms: [CONTEXT.md](CONTEXT.md). Decisions: [docs/adr/](docs/adr/). Commands: [README.md](README.md); run the checks in [ci.yml](.github/workflows/ci.yml) before calling work done.

## Privacy: the public repo is synthetic

The real export (`the_bank.csv`) and the database (`data/`) are gitignored and stay on this machine.

- Test data is **synthetic**: invented card rows, invented amounts, generic Notes text, no real people's names.
- Results from the real ledger (totals, counts, row IDs) are reported in the terminal only. Commits, PR descriptions, docs and published pages use figures from synthetic data.
- Notes never reach Claude: the import leaves the Notes column unread, and agent tools and prompts see no Notes text.
- To check against the real export, point `TCG_BANK_DB` at a scratch file so `data/` stays the owner's.

## Working rules

- **Prove a test that passes first time:** break the code on purpose, watch the test fail, then restore it.
- **Branch per phase.** Commit and open PRs only when the owner asks.
- **The ledger is read-only.** The agent proposes Suggestions; the owner applies them in Notion by hand.
