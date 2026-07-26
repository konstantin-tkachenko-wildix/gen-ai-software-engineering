# Verified Research: 001-bill-splitting-errors

## Verification Summary
- Result: PASS
- Research Quality: B (Sound)
- References checked: 19 (18 correct, 1 incorrect)
- Snippets checked: 4 (4 matching)
- Verified against commit: 13aed0d

Method: every `file:line` reference was opened and the cited lines read; every
quoted snippet was compared character by character against the source (leading
indentation ignored); every arithmetic walk-through was re-executed in Node
against the real functions rather than accepted as written. Working tree was
confirmed clean for `src/` and `tests/` before verification, and `npm test` was
re-run (4 suites, 17 tests, all passing) to confirm the baseline the research
describes.

Reference accuracy breaks down as 7/7 for the substantive inline code references
(the ones a planner would act on) and 11/12 for the "Lines inspected" extents in
the research document's own References table.

## Verified Claims

| # | Claim | Reference | Verdict |
|---|-------|-----------|---------|
| 1 | `splitEvenly` computes one rounded share and fills every slot with it, discarding the remainder | `src/split.ts:10-11` | confirmed — line 10 is `const share = Math.round(totalCents / people);`, line 11 is `return new Array<number>(people).fill(share);` |
| 2 | £10.00 ÷ 3 yields `[333, 333, 333]`, summing to 999 — one cent missing | `src/split.ts:10-11` | confirmed — re-executed: sum 999, delta −1 |
| 3 | £20.00 ÷ 3 yields `[667, 667, 667]`, summing to 2001 — one cent *over*, opposite direction | `src/split.ts:10-11` | confirmed — re-executed: sum 2001, delta +1 |
| 4 | £5.00 ÷ 7 yields seven shares of 71, summing to 497 — three cents missing | `src/split.ts:10-11` | confirmed — re-executed: sum 497, delta −3 |
| 5 | Correct algorithm is `Math.floor(total / people)` for every share plus 1 cent to the first `total % people` shares, guaranteeing `sumShares === totalCents` | `src/split.ts:10-11`, `src/split.ts:14-15` | confirmed — sound; `sumShares` is a plain reduce with no rounding of its own |
| 6 | `applyDiscount` accepts `percentOff` with no bounds guard | `src/discount.ts:5-7` | confirmed — the function body is a single unguarded arithmetic return |
| 7 | 150% off £10.00 produces a discount of 1500 and a total of −500 | `src/discount.ts:5-7` | confirmed — re-executed: `applyDiscount(1000, 150) === -500` |
| 8 | `splitEvenly(-500, 2)` returns `[-250, -250]`, so each diner is "owed" £2.50 | `src/split.ts:10-11` | confirmed — re-executed: `[-250, -250]` |
| 9 | A −10% discount raises the bill to 1100 | `src/discount.ts:5-7` | confirmed — re-executed: `applyDiscount(1000, -10) === 1100` |
| 10 | `computeTotalCents` adds no validation before calling `applyDiscount` | `src/discount.ts:13-20` | confirmed — lines 13-20 are exactly the `computeTotalCents` declaration and body; body is two statements, no guards |
| 11 | `runSplit` adds no validation; the flag value flows unchecked to `computeTotalCents` | `src/cli.ts:32-51` | confirmed — lines 32-51 are exactly `runSplit`; line 36 reads `Number(flags.discount ?? '0')` and line 38 passes it straight through |
| 12 | `addTip` has the same absence of validation (noted, not a reported symptom) | `src/discount.ts:9-11` | confirmed — lines 9-11 are exactly `addTip`, unguarded |
| 13 | `execSync` receives a raw shell command string with the path interpolated unquoted | `src/export.ts:10` | confirmed — line 10 is `` execSync(`echo ${body} > ${target}`); `` |
| 14 | `target` is built correctly by `path.join`; for `title = "monday lunch"`, `outDir = "."` it is `"monday lunch.txt"` | `src/export.ts:9` | confirmed — line 9 matches the quote exactly; re-executed `path.join('.', 'monday lunch.txt')` → `"monday lunch.txt"` |
| 15 | The shell word-splits the unquoted redirect: `monday` becomes the redirect destination and `lunch.txt` a trailing argument to `echo`, creating a file named `monday` | `src/export.ts:10` | confirmed — matches POSIX and `cmd.exe` redirection semantics and the machine that produced a file called `monday` |
| 16 | `body` is also unquoted, so shell metacharacters in the body would be misinterpreted (secondary hazard) | `src/export.ts:10` | confirmed — `${body}` is interpolated bare into the command string |
| 17 | Replacing `execSync` with `fs.writeFileSync` removes the shell entirely and handles any OS-legal path | `src/export.ts:10` | confirmed — sound; no other code depends on the shell invocation |
| 18 | `src/auth.ts` is an admin-token check, not involved in any symptom | `src/auth.ts:5-12` | confirmed — constant plus a strict equality check |
| 19 | `src/index.ts` just calls `runCli` and exits | `src/index.ts:4-6` | confirmed |
| 20 | `src/cli.ts` is pass-through with no additional bugs beyond the unvalidated `discountPercent` | `src/cli.ts:20-74` | confirmed for the three reported symptoms |
| 21 | `tests/split.test.ts` only tests exact-division cases (1000÷4, 900÷3), so the rounding bug is never exercised | `tests/split.test.ts:5`, `tests/split.test.ts:9` | confirmed — both assertions divide exactly; the only other case is the `people < 1` throw |
| 22 | `tests/discount.test.ts` tests valid percentages (0%, 10%, 20%) only, no boundary values | `tests/discount.test.ts:5-25` | confirmed — 10, 0, 20, then 0/0 and 20/10; nothing above 100 or below 0 |
| 23 | `tests/cli.test.ts` covers an exactly-divisible split and the admin-token guard; no tests for the three symptoms | `tests/cli.test.ts:11`, `tests/cli.test.ts:17` | confirmed — the split case is 20.00 ÷ 4 |
| 24 | The baseline suite is green, so the bugs are uncovered by tests | `tests/**` | confirmed — `npm test`: 4 suites, 17 tests, all passing |

## Discrepancies Found

| # | What the research said | What the source says | Severity |
|---|------------------------|----------------------|----------|
| 1 | Finding 3: the second machine "failed outright" because "the shell raises a parse error … depending on the shell's redirect-error behaviour when `lunch.txt` is a non-existent path expression" | No shell behaves this way. In POSIX `sh`, `echo <body> > monday lunch.txt` is parsed by stripping the redirection, leaving `echo <body> lunch.txt` redirected into `monday` — it succeeds silently. `cmd.exe` does the same. `lunch.txt` is a plain word, not a "path expression", and produces no parse error. The reported outright failure is far more likely to come from the *other* unquoted operand (`${body}`, discrepancy-free as a finding but the actual likely trigger) or from a missing `outDir`. The stated mechanism is speculation presented in the same declarative register as the verified parts. | minor |
| 2 | Areas Checked and Cleared: `src/money.ts` … "they handle the £/$ formatting correctly" | `formatCents` (`src/money.ts:14-18`) hardcodes a single currency symbol: `` return `${sign}$${(absolute / 100).toFixed(2)}`; ``. There is no £ handling anywhere in the file, and the tests assert `'$12.10'` and `'-$5.00'`. The bug report is written in £ throughout while the CLI prints `$`. Clearing the file was the right call — this is not one of the three symptoms and the out-of-scope note forbids changing the output format — but the justification as written is inaccurate. | minor |
| 3 | Research References table: `context/bugs/001-bill-splitting-errors/bug-context.md` — lines inspected `1-61` | The file is 60 lines (`wc -l` = 60; the last line is line 60, "retraining two sites is not on the table for a bug fix."). Line 61 does not exist. | minor |
| 4 | `## Open Questions` — "None." | `bug-context.md:41-42` explicitly poses one: "We have no idea what the intended behaviour is at the boundary. Decide something sensible and defensible for a till." Finding 2 correctly locates the missing validation but never proposes or flags the boundary policy (reject vs. clamp at 0-100, and what to do with a negative percentage), unlike Findings 1 and 3 which each name a concrete fix. Declaring no open questions understates the one genuine design decision the planner must make. | minor |

Note, not a discrepancy: Finding 1 states that £20.00 ÷ 3 comes out one cent **over**, whereas `bug-context.md:29-30` says "the same thing happens" (implying a penny missing). The research is right and the bug report is imprecise — `Math.round(666.666…)` rounds up. The research flagged the divergence explicitly ("different rounding direction") rather than bending its numbers to match the report, which is the correct behaviour and is confirmed by execution.

## Research Quality Assessment
- Reference accuracy: 18/19 (7/7 inline code references; 11/12 References-table extents)
- Snippet fidelity: 4/4
- Claim support: 22/24
- Coverage: 3/3 symptoms
- Actionability: yes
- **Level: B (Sound)**
- Reasoning: Every one of the seven substantive code references resolves to exactly
  the lines claimed, all four quoted snippets are character-for-character identical
  to the source, and every arithmetic walk-through reproduces exactly when
  re-executed against the real functions — including the £20 case where the research
  contradicts the bug report and is correct to do so. All three symptoms are traced
  to a specific root cause with a named fix, so a planner can proceed without
  re-researching. It falls short of A on four minor slips: one speculative shell
  mechanism stated as fact, one inaccurate justification in the cleared-areas
  section, an off-by-one in the document's own lines-inspected table, and "Open
  Questions: None." despite the bug context explicitly delegating the discount
  boundary policy. None of these touches a root cause, a fix direction, or a
  snippet's meaning, so the document is well clear of C and nowhere near D — no
  reference is fabricated and no snippet misrepresents behaviour.

### Note for the Bug Planner
The one thing this research leaves genuinely open is the discount boundary policy
for Symptom 2. `bug-context.md:41-42` hands that decision to the pipeline rather
than specifying it; the research did not resolve it. Decide it explicitly (a
till-defensible reading: reject any `--discount` outside 0-100 with a non-zero
exit rather than silently clamping, and apply the same guard to `--tip` for
negatives), and note that `addTip` (`src/discount.ts:9-11`) shares the same
missing guard even though no symptom reported it.

## References
- `src/split.ts:1-16` (full file; lines 5-8, 10-11, 14-15 examined in detail)
- `src/split.ts:10`
- `src/split.ts:11`
- `src/split.ts:14-15`
- `src/discount.ts:1-20` (full file)
- `src/discount.ts:5-7`
- `src/discount.ts:9-11`
- `src/discount.ts:13-20`
- `src/export.ts:1-12` (full file)
- `src/export.ts:9`
- `src/export.ts:10`
- `src/cli.ts:1-74` (full file)
- `src/cli.ts:20-30`
- `src/cli.ts:32-51`
- `src/cli.ts:36`
- `src/cli.ts:38`
- `src/cli.ts:46-47`
- `src/cli.ts:53-60`
- `src/cli.ts:62-74`
- `src/money.ts:1-18` (full file)
- `src/money.ts:6-12`
- `src/money.ts:14-18`
- `src/auth.ts:1-12` (full file)
- `src/auth.ts:5`
- `src/auth.ts:7-12`
- `src/index.ts:1-6` (full file)
- `tests/split.test.ts:1-21` (full file)
- `tests/split.test.ts:5`
- `tests/split.test.ts:9`
- `tests/split.test.ts:13`
- `tests/split.test.ts:19`
- `tests/discount.test.ts:1-27` (full file)
- `tests/discount.test.ts:5`
- `tests/discount.test.ts:9`
- `tests/discount.test.ts:15`
- `tests/discount.test.ts:21`
- `tests/discount.test.ts:25`
- `tests/money.test.ts:1-25` (full file)
- `tests/money.test.ts:19`
- `tests/money.test.ts:23`
- `tests/cli.test.ts:1-21` (full file)
- `tests/cli.test.ts:11`
- `tests/cli.test.ts:13`
- `tests/cli.test.ts:17`
- `context/bugs/001-bill-splitting-errors/bug-context.md:1-60` (full file; line 61 does not exist)
- `context/bugs/001-bill-splitting-errors/research/codebase-research.md:1-163` (document under verification)
