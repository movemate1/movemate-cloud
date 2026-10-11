# Synthetic Transaction Dataset

Fictional INR bank transactions for developing and conducting controlled tests of a Subscription & Spending Leak Detector. The default dataset contains 300 transactions from 1 January through 30 June 2026. No real banking information or external APIs are used.

## Schema

`transactions.csv` contains transaction inputs only; detection labels are kept separately.

| Column | Meaning |
| --- | --- |
| `transaction_id` | Nonempty, unique transaction identifier in valid datasets. |
| `date` | Calendar date in `YYYY-MM-DD` format, within the observation window. |
| `description` | Raw, nonempty merchant description; preserve merchant-name variations. |
| `amount` | Positive INR magnitude with exactly two decimal places. |
| `currency` | `INR`. |
| `direction` | `debit` or `credit`; amounts themselves are never signed. |
| `status` | `posted`, `pending`, or `failed`. |

Net posted outflow = posted debits − posted credits. Failed and pending charges are excluded; posted refunds reduce net spending. Each transaction's date determines its accounting month. Money is generated using integer paise internally.

## Generate and validate

Requires Python 3.9+; both scripts use only the standard library. Place the scripts in the same working directory, then run:

```bash
python generate_transactions.py --output-dir . --seed 42 --target-count 300
python validate_datasets.py --data-dir . --require-fixtures
```

Generation writes `transactions.csv`, `ground_truth.json`, and the fixture suite below, replacing existing outputs at those paths. The seed makes generation reproducible; deliberate schedules are generated separately from randomized background purchases. Billing dates are clamped to the last valid day of each month.

To validate only the supplied main dataset when fixtures are absent:

```bash
python validate_datasets.py --data-dir .
```

The validator checks schema, identifiers, dates, money, ground-truth references, schedules, aliases, price changes, retries, refunds, and documented fixture faults. It recomputes totals from CSV values and compares them with ground truth without modifying data. It reports pass/fail with actionable errors; exit code `0` means all requested checks passed and `1` means failure. Without `--require-fixtures`, an absent fixture suite is reported as skipped.

## Fixtures

| Directory | Contents and purpose |
| --- | --- |
| `fixtures/clean/` | Valid `transactions.csv` and `ground_truth.json` with the deliberate merchant aliases. |
| `fixtures/messy/` | Valid CSV and matching ground truth; descriptions vary in case, whitespace, punctuation, Unicode, and reference suffixes. Transaction IDs, amounts, dates, and canonical merchant links are preserved. |
| `fixtures/invalid/` | CSV with 14 isolated faults, one changed field per affected row, plus `expected_errors.json`; no ground-truth JSON is generated here. |

Invalid faults cover missing/duplicate IDs, invalid dates or dates outside the window, empty descriptions, zero/negative/nonnumeric or incorrectly formatted amounts, and unsupported currency, direction, or status. The manifest records each fault's location, original and invalid values, expected error code, and rejection response. The invalid-fixture test passes when exactly the documented faults are detected and isolation is verified; this does not make its CSV valid. Totals are withheld for invalid data.

## Ground truth

`ground_truth.json` records provenance and evaluation rules, canonical merchants and aliases, transaction labels linked by `transaction_id`, recurring groups, price-change events, possible service overlaps, retry/refund relationships, and expected overall, monthly, and subscription-only posted-spending totals. Use the matching ground truth for each valid fixture. Keep these answer labels out of uploaded CSV inputs and detector features.

## Expected scenarios

| Pattern | Expected finding |
| --- | --- |
| StreamNest ₹299/month; NoteHarbor ₹199/month under three aliases | Monthly subscriptions; NoteHarbor aliases resolve to one merchant. |
| CloudCrate ₹149/month in January–March, ₹179/month in April–June | Sustained ₹30 increase (20.13%), first observed on 15 April. |
| PixelForge Store ₹2,499 once | One-time purchase. |
| FreshBasket every Saturday, ₹850–₹1,450; Maple Court Housing ₹12,000/month | Regular nonsubscription spending. |
| StreamNest and ViewBloom ₹349/month | Possible overlapping video services requiring user review. |
| TuneTrail ₹129/month; failed charge on 20 March, posted retry on 22 March | One successful March payment; failed attempt excluded from totals. |
| FitOrbit ₹499/month; two posted charges on 25 May | Possible duplicate charge requiring review; both count in posted totals. |
| LearnLoom ₹799 purchases with a full February refund and ₹300 April refund | Refund relationships and reduced net spending; subscription status unconfirmed. |
| TaskPebble ₹249 once in June | Insufficient history to establish recurrence. |
| PendingCart ₹459 pending on 30 June | Excluded from posted totals. |
| Random background purchases (223 at the default count) | One purchase per distinct fictional merchant; no additional merchant recurring groups. |

## Limitations

This data supports development and controlled testing. Passing these tests does not prove real-world detection accuracy. Six months of deliberately constructed patterns and limited description variations do not represent the full diversity of bank statements or customer behavior.

Transactions alone do not establish service usage, cancellation, account ownership, the cause of a price increase, whether overlapping services are unnecessary, or whether a duplicate charge is an error. The dataset does not identify actual unused subscriptions or prove waste; ambiguous findings remain review candidates.
