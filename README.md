# The TCG Bank

A Python backend for a Pokémon trading card business ledger. It imports the
business's buy, sell and trade records, computes numbers that can be trusted
from them, and lets Claude answer questions and write insight reports on top.

> Work in progress. The public repo runs only on a synthetic dataset; the
> real ledger stays private.

## Getting started

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync          # create .venv with Python 3.13 and install everything
uv run pytest    # run the tests
uv run ruff check .  # lint
```

## Design

- [CONTEXT.md](CONTEXT.md): the domain glossary
- [docs/adr/](docs/adr/): architecture decision records
