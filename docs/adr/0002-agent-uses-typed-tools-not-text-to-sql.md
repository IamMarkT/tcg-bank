# The agent queries through typed domain tools, not generated SQL

Claude explores the ledger by calling a fixed set of typed tools built on the domain layer (for example inventory summaries, Realized Profit by period, filtered Item queries), rather than writing SQL or pandas that runs against the tables. The raw columns are misleading (junk Sell Prices, the stored `Profit`, "NULL" statuses, Partner Splits), so generated queries would reproduce exactly the errors ADR-0001 corrects. Typed tools also keep the agent read-only, keep Notes out of its context, and make answers testable with evals.

## Considered Options

- **Text-to-SQL or text-to-pandas in a sandbox**: more open-ended exploration, but correctness depends on Claude re-deriving the domain rules every time, and private columns are harder to keep out of reach.

## Consequences

- A question the tools can't answer is answered as a gap, which tells us which tool to add next, rather than with an improvised query.
