# Bug Context: 001 — Bill splitting errors

Reported by: front-of-house staff at two sites, over three days
Triaged by: support
Severity: high — affects money taken at the till

## Background

`receipt-split` is the small CLI the waiting staff use to split a table's bill.
It takes a total, a number of diners, an optional tip percentage and an optional
discount percentage, and prints what each person owes. Managers can also export a
receipt to a file for the day's paperwork.

Run it with:

```bash
npx tsx src/index.ts split --total 10.00 --people 3
npx tsx src/index.ts export --title monday --body "..." --out . --token <token>
```

Three separate complaints have come in. Nobody has looked at the code yet.

## Symptom 1 — the split does not add up

A £10.00 bill split three ways prints £3.33 each, and the receipt's own
"Shares sum to" line reads £9.99. A penny goes missing on every bill that does
not divide exactly. On a busy Saturday the till is consistently short.

The same thing happens with a £20.00 bill split three ways, and with £5.00 split
seven ways. Bills that divide exactly are fine.

## Symptom 2 — a large discount makes the total negative

A manager mistyped a discount as `150` instead of `15`. Instead of refusing it,
the app printed a total of **minus £5.00** and told the waiter to hand £2.50 to
each of the two diners.

Staff also report that entering a negative discount makes the bill go **up**,
which nobody expected.

We have no idea what the intended behaviour is at the boundary. Decide something
sensible and defensible for a till.

## Symptom 3 — exporting a receipt with a space in the title

`--title "monday lunch"` does not produce `monday lunch.txt`. On one machine it
created a file called `monday` with the rest of the arguments spilled into it; on
another it failed outright. Titles that are a single word appear to work.

## What we know

- The baseline test suite is green, so whatever is wrong is not covered by it.
- Nothing here is a recent regression; the CLI has behaved this way since it
  shipped.
- Money is handled in integer pence internally, which is the intended design.

## Out of scope

Do not redesign the CLI's arguments or output format. Staff are used to it, and
retraining two sites is not on the table for a bug fix.
