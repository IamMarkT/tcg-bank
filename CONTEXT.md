# The TCG Bank

The ledger of a Pokémon trading card business: every physical item bought, traded for, held, graded, sold, or otherwise disposed of, plus the business's minor expenses.

## Language

### Things in the ledger

**Item**:
One physical product the business owns: a single card (Single), a graded card (Slab), or a sealed product (Sealed). Never a quantity.
_Avoid_: Card (too narrow), row, record, product

**Lot**:
A bundle acquired together, recorded as one entry holding only the Cost Basis not yet broken out into individual Items. A Lot and its Items never count the same dollars twice.
_Avoid_: Batch, bundle

**Itemize**:
To break part of a Lot out into individual Items, moving that share of the Lot's Cost Basis onto them.
_Avoid_: Break down, split out

**Expense**:
A business cost that is not an Item: Supplies, Subscriptions, Table Fees. Tracked loosely and lower priority than Items.
_Avoid_: Fee, overhead

**Partner Split**:
An Item co-owned with a partner, usually 50/50. Its Cost Basis and its sale proceeds are only the business's share.
_Avoid_: Split, w/ partner

### Where an Item is

**Inventory**:
Items the business currently holds for sale.
_Avoid_: Stock, running inventory

**Grading Pipeline**:
Items temporarily away from Inventory for grading, either queued ("Ready to be Graded") or submitted ("In-Grading").
_Avoid_: Away, out for grading

**Holding**:
Items owned but deliberately kept out of Inventory and not for sale ("Personal Collection"). They may return to Inventory.
_Avoid_: Personal Collection, PC

**Unverified**:
Sealed Items recorded before tracking began and not yet confirmed to be physically owned.
_Avoid_: NULL, unknown

**Disposed**:
An Item that has permanently left the business: Sold, Traded, Ripped, or Lost.
_Avoid_: Moved, gone, closed

**Pre-Tracking History**:
Items Disposed before 2026, when Date Moved was not yet recorded. They count as Disposed but fall in no period. An undated Disposed Item acquired in 2026 or later is not Pre-Tracking History: its Date Moved is missing.
_Avoid_: Undated, legacy, missing date

**Complete**:
A Lot or Expense whose transaction is finished. It is the Lot/Expense counterpart of Disposed.
_Avoid_: Done, closed

### Trades

**Trade**:
An exchange in which the business gives up one or more Items, possibly with cash, and receives one or more Items, in any N-to-M shape. A Trade realizes no profit.
_Avoid_: Swap

**Trade Allocation**:
How the Cost Basis given up in a Trade is spread over the Items received, in proportion to each received Item's share of the received side's market value. It is calculated by hand.
_Avoid_: Cost split

**Zeroed Out**:
An Item received in a Trade with a Cost Basis of $0 because none of the given-up basis was allocated to it.
_Avoid_: In For 0

**Rip**:
Opening a sealed Item. Like a Trade, it realizes no profit: the sealed Item's Cost Basis is allocated across the Items pulled from it.
_Avoid_: Open, break

**Basis Transfer**:
Any event that moves Cost Basis from Disposed Items to new Items without realizing profit, namely a Trade or a Rip.
_Avoid_: Rollover

### Money and time

**Cost Basis**:
What the business has invested in an Item, including grading fees once the Item returns as a Slab. For an Item received in a Basis Transfer, it comes from the allocation.
_Avoid_: My Cost, price paid

**Sale Proceeds**:
The gross amount the business received for a Sold Item, before channel fees or shipping.
_Avoid_: Sell Price (on non-Sold Items it is junk data)

**Realized Profit**:
Sale Proceeds minus Cost Basis for a Sold Item, or minus the full Cost Basis for a Lost Item. Basis Transfers realize nothing.
_Avoid_: Profit (the stored column, which is unreliable for Traded Items)

**Sales Channel**:
Where a sale happened, such as eBay, Whatnot, or in person.
_Avoid_: Sold via Whatnot, platform

**Acquisition Method**:
How the business paid to acquire an Item: cash, card, app, Trade, or a mix.
_Avoid_: Received Via

**Sale Payment Method**:
How a buyer paid the business for a sold Item.
_Avoid_: Paid Via

**Mixed Payment**:
An acquisition paid for with more than one method (for example cash plus a Trade), recorded with a note listing each method, for tax purposes.
_Avoid_: Split payment

### Working with the ledger

**Snapshot**:
The ledger as it stood in one export from Notion. Snapshots are never changed; the newest one is the current ledger, and earlier ones are its history.
_Avoid_: Run, import, version

**Suggestion**:
A change to the ledger that Claude proposes and the owner applies by hand in Notion. It is open until it is applied or dismissed, and closes automatically when a later import shows the fix.
_Avoid_: Fix, edit, correction

**Insight Report**:
An on-demand, Claude-written report of patterns, anomalies and trends found in the ledger.
_Avoid_: Summary, digest

### Dates

**Date Acquired**:
When an Item entered the business.

**Date Moved**:
When an Item became Disposed; for a Lost Item, when the loss was noticed. Realized Profit is reported by this date.
_Avoid_: Sold date, exit date

**Date Submitted**:
When an Item was sent off for grading.
