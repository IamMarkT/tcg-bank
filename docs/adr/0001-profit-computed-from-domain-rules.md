# Profit is computed from domain rules, not read from the ledger

The Notion ledger stores `Profit` as `Sell Price − My Cost` on every row. Traded Items carry junk Sell Prices (usually $0), so every Trade books a loss equal to the outgoing Item's full cost, even though that basis was already passed on by hand to the Items received. The backend therefore ignores the stored `Profit`, `Formula` and `Expected Return` columns and computes Realized Profit itself. Only Sold Items realize Sale Proceeds minus Cost Basis, and only Lost Items realize a loss of their full Cost Basis. Basis Transfers (Trades and Rips) realize nothing.

## Consequences

- Totals from the backend will deliberately differ from totals in Notion. The import's data-quality report should show the gap, so the difference reads as a correction, not a bug.
- Sell Price on any Item that isn't Sold is ignored rather than "fixed" in the database. The ledger stays read-only, and cleanup happens through Suggestions.
