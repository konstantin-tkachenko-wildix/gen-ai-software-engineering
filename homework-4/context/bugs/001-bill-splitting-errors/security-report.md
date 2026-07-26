# Security Report: 001-bill-splitting-errors

## Scope

Baseline commit reviewed: `13aed0d` (working tree modified by phase 4 — `src/cli.ts`,
`src/discount.ts`, `src/export.ts`, `src/split.ts`).

Changed files, taken from `context/bugs/001-bill-splitting-errors/fix-summary.md`:

| File | Read in full |
|---|---|
| `src/split.ts` | yes |
| `src/discount.ts` | yes |
| `src/cli.ts` | yes |
| `src/export.ts` | yes |

One-hop extension (callees of, and guards on, the changed files):

| File | Why in scope |
|---|---|
| `src/auth.ts` | `isAdmin` is the **authorisation guard** on the `export` command, which is the only path that reaches the changed `src/export.ts` |
| `src/money.ts` | called by the changed `runSplit` (`parseAmountToCents`, `formatCents`) |
| `src/index.ts` | process entry point; determines what happens to exceptions that escape `runCli` |
| `package.json`, `package-lock.json` | dependency surface |

Entry point: `src/index.ts:4` → `runCli(process.argv.slice(2))`. All
user-controlled input arrives as CLI flags parsed at `src/cli.ts:20-30`, and
flows to two sinks: money arithmetic (`split`) and a filesystem write (`export`).

**Positive note on the fix.** Change 5 removed a real command-injection sink.
The pre-fix `execSync(\`echo ${body} > ${target}\`)` at `src/export.ts:10`
interpolated two attacker-controlled strings into a shell command; `--body
'x; rm -rf ~'` was arbitrary command execution. `fs.writeFileSync` has no shell,
so that class of defect is gone. No `child_process`, `exec`, `eval`, or
`new Function` remains anywhere in `src/` (verified by search). The findings below
are what the fix did **not** address.

---

## Findings

### HIGH: Admin token hardcoded in source, so the `export` authorisation gate is not a gate

- Location: `src/auth.ts:5`
- Category: hardcoded secret
- Description: The only credential protecting the privileged `export` command is a
  string literal committed to the repository:
  ```ts
  const ADMIN_TOKEN = 'hw4-admin-2f9c1e77';
  ```
  There is no environment variable, no keystore, no hash. The secret is in git
  history, in every clone, in every build artifact, and in `dist/index.js` after
  `npm run build`. It cannot be rotated without a code change and redeploy, and
  revoking it retroactively is impossible because every past checkout still
  contains it.
- Attack scenario:
  1. Attacker reads the token from any copy of the source — a public or leaked
     repo, a published tarball, `strings dist/index.js`, or `git log -p src/auth.ts`
     even after a later removal.
  2. Attacker runs the privileged command:
     ```bash
     npx tsx src/index.ts export --title report --body "..." --out . --token hw4-admin-2f9c1e77
     ```
  3. `isAdmin` returns `true` at `src/auth.ts:11`; `runExport` (`src/cli.ts:59`)
     proceeds to the filesystem write.
- Impact: Complete bypass of the export authorisation check for anyone who has
  ever seen the source. This is the precondition that makes the path-traversal
  finding below reachable in any deployment where the CLI is fronted by a service.
- Remediation: Load the secret from the environment, fail closed when it is
  absent, and compare it in constant time (this also fixes the next finding):
  ```ts
  import { timingSafeEqual } from 'node:crypto';

  export function isAdmin(token: string | undefined): boolean {
    const expected = process.env.RECEIPT_SPLIT_ADMIN_TOKEN;
    if (!token || !expected) {
      return false; // fail closed: no configured secret means no admin
    }
    const a = Buffer.from(token, 'utf8');
    const b = Buffer.from(expected, 'utf8');
    if (a.length !== b.length) {
      return false;
    }
    return timingSafeEqual(a, b);
  }
  ```
  Then rotate `hw4-admin-2f9c1e77` — it must be treated as permanently
  compromised — and purge it from git history.

### MEDIUM: Path traversal in `exportReceipt` — attacker-controlled write outside the output directory

- Location: `src/export.ts:9` (`path.join`), `src/export.ts:10` (`fs.writeFileSync`)
- Category: missing validation (path containment)
- Description: `title` is concatenated into a path with no containment check:
  ```ts
  const target = path.join(outDir, `${title}.txt`);
  fs.writeFileSync(target, body);
  ```
  `path.join` **normalises** `..` segments rather than rejecting them, so the
  resulting path is not guaranteed to be inside `outDir`. There is no check that
  `target` resolves under `outDir`, no rejection of separators or `..` in `title`,
  no `flag: 'wx'` to prevent clobbering an existing file, and no length or
  character-set validation. Change 5 fixed the shell-injection half of this line
  and left the path-construction half exactly as it was. Both `title` and `body`
  are fully attacker-controlled (`src/cli.ts:63`).
- Attack scenario: assume a receipts service that runs the CLI with a fixed
  `--out /var/receipts` and passes a user-supplied receipt name through to
  `--title`. The attacker supplies the name `../../../var/www/html/robots`:
  ```bash
  npx tsx src/index.ts export \
    --title '../../../var/www/html/robots' \
    --body 'User-agent: *
  Disallow: /' \
    --out /var/receipts \
    --token hw4-admin-2f9c1e77
  ```
  `path.join('/var/receipts', '../../../var/www/html/robots.txt')` normalises to
  `/var/www/html/robots.txt`, and `writeFileSync` truncates and overwrites it.
  The Windows form `--title '..\..\..\inetpub\wwwroot\robots'` works identically,
  since `path.win32.join` normalises both separator styles.
- Impact: Create-or-overwrite of any file the process can write, anywhere on the
  filesystem, with fully attacker-chosen contents. The forced `.txt` suffix keeps
  this short of straightforward code execution (an attacker cannot land exactly on
  `.bashrc`, `authorized_keys`, or `*.sh`), so the direct effect is integrity
  destruction and denial of service on `*.txt` targets — configuration, web-served
  files, logs, licence files. It rises to **HIGH** the moment the wrapper runs with
  more privilege than the caller, or the deployment has any `.txt`-extensioned file
  that is parsed as instructions.
  Rated MEDIUM rather than HIGH because in the default deployment — a human
  invoking the CLI directly — the attacker is the invoking user and gains no
  privilege they did not already have. The unusual-precondition clause applies.
- Remediation: Reduce `title` to a single path component, validate its shape, and
  assert containment before writing:
  ```ts
  export function exportReceipt(title: string, body: string, outDir: string): string {
    if (!/^[A-Za-z0-9 _-]{1,100}$/.test(title)) {
      throw new Error('title may contain only letters, digits, spaces, hyphens and underscores');
    }
    const root = path.resolve(outDir);
    const target = path.resolve(root, `${path.basename(title)}.txt`);
    if (target !== path.join(root, path.basename(target))) {
      throw new Error('refusing to write outside the output directory');
    }
    fs.writeFileSync(target, body, { encoding: 'utf8', flag: 'wx', mode: 0o600 });
    return target;
  }
  ```
  `flag: 'wx'` additionally turns a silent overwrite into an error, and
  `mode: 0o600` stops receipts being world-readable.

### MEDIUM: `NaN` and `Infinity` bypass the range guards added by Changes 2 and 3

- Location: `src/discount.ts:6` and `src/discount.ts:13`
- Category: missing validation
- Description: Both new guards are written as comparisons only:
  ```ts
  if (percentOff < 0 || percentOff > 100) { ... }   // discount.ts:6
  if (tipPercent < 0) { ... }                       // discount.ts:13
  ```
  Every comparison against `NaN` evaluates to `false`, so `NaN` satisfies both
  guards and passes straight through. `Infinity` satisfies the tip guard for the
  same reason it is not negative. `src/cli.ts:35-36` produces exactly these values,
  because `Number('NaN')` is `NaN`, `Number('abc')` is `NaN`, and
  `Number('Infinity')` is `Infinity` — and unlike `parseAmountToCents`
  (`src/money.ts:8`), neither percentage is ever passed through a
  `Number.isFinite` check. The guards therefore reject the literal inputs the
  regression tests use (`150`, `-10`) while admitting a whole class of invalid
  input the fix was written to exclude.
- Attack scenario:
  ```bash
  npx tsx src/index.ts split --total 10.00 --people 2 --discount NaN
  ```
  `applyDiscount(1000, NaN)` → `1000 - Math.round(1000 * NaN)` → `NaN`.
  `splitEvenly(NaN, 2)` then computes `base = Math.floor(NaN / 2) = NaN`,
  `remainder = NaN`, and `i < NaN` is `false` for every `i`, yielding
  `[NaN, NaN]`. The command exits **0** and prints `Total: $NaN` and
  `Per person (2): $NaN`. `--tip Infinity` is the same defect with
  `Total: $Infinity`. Neither raises an error and neither is logged as a failure.
- Impact: A caller can force the total to a non-numeric value while receiving a
  success exit code. Any consumer that parses this output, or any wrapper that
  treats exit code 0 as "charge computed", records a corrupted or zero amount —
  a billing-integrity failure that silently defeats the validation this phase
  added. Blast radius is limited to the invoking caller's own receipt, hence
  MEDIUM.
- Remediation: Validate finiteness first, in both functions:
  ```ts
  export function applyDiscount(amountCents: number, percentOff: number): number {
    if (!Number.isFinite(percentOff) || percentOff < 0 || percentOff > 100) {
      throw new RangeError(`discount must be a finite number between 0 and 100, got ${percentOff}`);
    }
    return amountCents - Math.round(amountCents * (percentOff / 100));
  }

  export function addTip(amountCents: number, tipPercent: number): number {
    if (!Number.isFinite(tipPercent) || tipPercent < 0) {
      throw new RangeError(`tip must be a finite number of 0 or more, got ${tipPercent}`);
    }
    return amountCents + Math.round(amountCents * (tipPercent / 100));
  }
  ```
  `Number.isFinite` rejects `NaN`, `Infinity`, and `-Infinity` in one predicate.
  Recommended for `tests/discount.test.ts` in phase 6.

### LOW: Admin token compared with `===`, leaking length and prefix through timing

- Location: `src/auth.ts:11`
- Category: insecure comparison
- Description: `return token === ADMIN_TOKEN;` — JavaScript string equality
  short-circuits on the first differing byte and on a length mismatch, so
  comparison time correlates with how much of the supplied token is correct. A
  correct-token check should not be data-dependent in time.
- Attack scenario: An attacker who can invoke `isAdmin` repeatedly and measure it
  — realistically only if the CLI is wrapped in a network service that calls
  `runExport` per request — submits tokens of each candidate length to learn the
  secret's length, then extends a known prefix one character at a time, keeping
  whichever character measures slowest, and recovers the token in roughly
  `62 × 20` requests rather than `62^20`.
- Impact: Recovery of the admin token without ever seeing the source, and thus
  authorisation bypass on `export`.
- Remediation: Use `crypto.timingSafeEqual`, as shown in the HIGH finding above.
  Rated LOW in isolation only because the same secret is already published in
  source (see the HIGH finding), so no attacker needs this attack today. Once the
  token moves to an environment variable, this becomes the *only* remaining way in
  and must be fixed in the same change.

### LOW: Unhandled exceptions still escape `runSplit`, crashing the process with a stack trace

- Location: `src/cli.ts:33` (`parseAmountToCents`), `src/cli.ts:44` (`splitEvenly`)
- Category: missing validation
- Description: Change 4 wrapped exactly one call — `computeTotalCents` — in
  `try/catch`. The two other throwing calls in the same function sit outside it:
  `parseAmountToCents(flags.total ?? '0')` on line 33 runs *before* the `try`
  block, and `splitEvenly(totalCents, people)` on line 44 runs *after* it. Both
  throw on input a user can supply: `parseAmountToCents` throws for any
  non-numeric `--total` (`src/money.ts:9`), and `splitEvenly` throws for any
  `--people` that is not a positive integer (`src/split.ts:7`). Nothing above
  them catches — `runCli` has no handler, and `src/index.ts:4` calls it bare — so
  the exception terminates the process.
- Attack scenario:
  ```bash
  npx tsx src/index.ts split --total abc --people 2     # throws at cli.ts:33
  npx tsx src/index.ts split --total 10.00 --people 0   # throws at cli.ts:44
  ```
  Instead of the clean `{ code: 1, output: <message> }` contract that Change 4
  established, Node prints an uncaught-exception stack trace to stderr and exits
  non-zero without the `CliResult` structure.
- Impact: The stack trace discloses absolute filesystem paths and the internal
  module layout — minor information disclosure — and any wrapper that reads
  `CliResult` gets no result object at all, so error handling in the caller is
  inconsistent between validation failures that are caught and ones that are not.
  No memory-safety or authorisation consequence.
- Remediation: Move both calls inside the existing `try`, so all validation
  failures leave through one path:
  ```ts
  let totalCents: number;
  let shares: number[];
  try {
    const subtotalCents = parseAmountToCents(flags.total ?? '0');
    totalCents = computeTotalCents(subtotalCents, tipPercent, discountPercent);
    shares = splitEvenly(totalCents, people);
  } catch (err) {
    return { code: 1, output: err instanceof Error ? err.message : String(err) };
  }
  ```
  (`subtotalCents` is also printed at `src/cli.ts:47`, so hoist it or recompute
  it inside the block.) A top-level `try/catch` in `src/index.ts` is worthwhile
  belt-and-braces regardless.

### LOW: `--people` is unbounded, so one flag can exhaust process memory

- Location: `src/cli.ts:34` (`Number(flags.people ?? '1')`), `src/split.ts:12` (`Array.from`)
- Category: missing validation
- Description: `splitEvenly` validates that `people` is a positive integer but
  imposes no upper bound, then allocates an array of that length:
  `Array.from({ length: people }, ...)`. A bill is never split between more than
  a handful of diners, so there is no legitimate large value.
- Attack scenario:
  ```bash
  npx tsx src/index.ts split --total 10.00 --people 500000000
  ```
  Node attempts to materialise a 500-million-element number array — several GB —
  and either hangs the process for a long time or aborts with
  `JavaScript heap out of memory`. `--people 1e10` instead throws an uncaught
  `RangeError: Invalid array length` from `Array.from`, which also escapes
  `runSplit` (see the previous finding). Pre-existing rather than introduced:
  the old `new Array(people).fill(share)` allocated the same way.
- Impact: Denial of service on the invoking process. For a directly-invoked CLI
  the attacker only starves themselves; behind a wrapper that spawns the CLI per
  request it is a cheap memory-exhaustion vector against the host.
- Remediation: Add a sane ceiling in `splitEvenly` next to the existing check:
  ```ts
  const MAX_PEOPLE = 1000;
  if (!Number.isInteger(people) || people < 1 || people > MAX_PEOPLE) {
    throw new Error(`people must be an integer between 1 and ${MAX_PEOPLE}`);
  }
  ```

### INFO: `writeFileSync` call omits encoding, mode, and existence handling

- Location: `src/export.ts:10`
- Category: other (hardening)
- Description: `fs.writeFileSync(target, body)` relies on defaults: no explicit
  `encoding`, permissions from the default `0o666` minus umask (commonly
  world-readable), and truncate-on-exist. It also assumes `outDir` exists — if it
  does not, the `ENOENT` propagates out of `runExport` uncaught, exactly as in the
  LOW finding above, since `src/cli.ts:63` has no `try/catch`.
- Impact: Receipts, which contain customer billing data, may land world-readable;
  a wrong `--out` produces a stack trace rather than a message. No exploit path in
  its own right.
- Remediation: Covered by the MEDIUM remediation above
  (`{ encoding: 'utf8', flag: 'wx', mode: 0o600 }`), plus wrapping the
  `exportReceipt` call in `runExport` in the same `try/catch` shape used by
  `runSplit`.

---

## Checks Performed

| Category | Result |
|---|---|
| Injection — command / shell | clear. The pre-existing `execSync` sink at `src/export.ts:10` was removed by Change 5; a repository-wide search for `child_process`, `execSync`, `exec(`, `spawn`, `eval(`, `new Function`, and `require(` over `src/` returns no matches. |
| Injection — path / filesystem | **1 finding** (MEDIUM, `src/export.ts:9`) — `path.join` with unvalidated `title`, no containment assertion. |
| Injection — template / SQL / NoSQL | not applicable. No database, ORM, query builder, or template engine anywhere in the project; the only sinks are `fs.writeFileSync` and `console.log` (`src/index.ts:5`). |
| Hardcoded secrets | **1 finding** (HIGH, `src/auth.ts:5`). No other credential-like literal exists in tracked source — a case-insensitive search for `token`, `secret`, `password`, `apikey`, `api_key`, and `credential` across the repo outside `node_modules` returns only this constant, CLI usage/help text, docs, and tests. No `.env` file is present, and no code reads `process.env`. |
| Insecure comparison | **1 finding** (LOW, `src/auth.ts:11`) — the only secret comparison in the codebase, and it uses `===`. |
| Missing validation | **3 findings** — `NaN`/`Infinity` bypass (MEDIUM, `src/discount.ts:6,13`), incomplete exception containment (LOW, `src/cli.ts:33,44`), unbounded `people` (LOW, `src/cli.ts:34` / `src/split.ts:12`). `src/money.ts:8` does check `Number.isFinite` and is correct. |
| Integer / rounding correctness of the fix | clear. The Change 1 remainder distribution at `src/split.ts:10-12` is sound for non-negative `totalCents`: `base = floor(t/p)`, `remainder = t - base*p ∈ [0, p)`, and the shares provably sum to `t`. For negative totals `Math.floor` rounds away from zero, so `remainder` stays in `[0, p)` and the invariant still holds. No overflow concern — cent values are far inside `Number.MAX_SAFE_INTEGER`. |
| Unsafe dependencies | clear, with one caveat. `package.json` declares **no runtime dependencies** — only six mainstream devDependencies (`jest`, `ts-jest`, `tsx`, `typescript`, `@types/jest`, `@types/node`), none of which ship in a production artifact. Change 5 removed a `node:child_process` import and added `node:fs`, both builtins, so the dependency surface did not grow. Spot-checked the transitive versions in `package-lock.json` that carry well-known advisories: `braces@3.0.3`, `micromatch@4.0.8`, `cross-spawn@7.0.6`, `brace-expansion@1.1.16`, `json5@2.2.3`, `semver@6.3.1` — all at or above their patched versions. Caveat: `npm audit` could not be executed in this session (the sandbox denied the command), so this is a manual review of the lockfile rather than a registry-backed advisory scan. Recommend running `npm audit` in CI. |
| XSS | not applicable. There is no HTML, no DOM, no template rendering, and no browser surface. The only output sink is `console.log` at `src/index.ts:5`. |
| CSRF | not applicable. There is no HTTP server, no route handler, no cookie or session handling. The sole entry point is `process.argv` at `src/index.ts:4`. |
| Authentication / authorisation | reviewed. One privileged command (`export`) behind one guard (`isAdmin`, `src/cli.ts:59`). The guard is correctly placed and fails closed on a missing token (`src/auth.ts:8`), and `runSplit` legitimately needs no authorisation. The guard's weakness is its secret, not its placement — see the HIGH finding. |

---

## Summary

| Severity | Count |
|---|---|
| CRITICAL | 0 |
| HIGH | 1 |
| MEDIUM | 2 |
| LOW | 3 |
| INFO | 1 |
| **Total** | **7** |

**Verdict: not safe to ship as-is.** Change 5 genuinely eliminated a
command-injection sink and the arithmetic in Changes 1–4 is correct for
well-formed input, but the fix left the underlying path-traversal in the same
line it rewrote, and the range guards it added are bypassable with `NaN`. The
hardcoded admin token in `src/auth.ts:5` is the single most serious issue and is
independent of this bug fix. Ship after fixing the HIGH finding (secret to
environment variable plus `timingSafeEqual`, and rotate the exposed token) and
both MEDIUM findings (path containment in `exportReceipt`, `Number.isFinite` in
`applyDiscount`/`addTip`); the three LOW findings and the INFO item are
same-sprint follow-ups. None of the seven require edits beyond the four files
phase 4 already touched, plus `src/auth.ts`.

---

## References

Every location inspected, in file order.

| Location | What was inspected |
|---|---|
| `src/auth.ts:5` | hardcoded `ADMIN_TOKEN` literal — HIGH finding |
| `src/auth.ts:7-9` | `isAdmin` signature and falsy-token early return; fails closed, correct |
| `src/auth.ts:11` | `token === ADMIN_TOKEN` — LOW finding |
| `src/cli.ts:1-5` | import graph, used to derive the one-hop scope |
| `src/cli.ts:12-18` | `USAGE` text; documents `--token` as a CLI flag (visible in shell history / process list) |
| `src/cli.ts:20-30` | `parseFlags` — no injection sink; later duplicate flags silently win over earlier ones, not a vulnerability |
| `src/cli.ts:33` | `parseAmountToCents` outside the `try` — LOW finding |
| `src/cli.ts:34` | `Number(flags.people ?? '1')` — unbounded and unchecked for `NaN` — LOW finding |
| `src/cli.ts:35-36` | `Number(flags.tip)` / `Number(flags.discount)` — source of the `NaN`/`Infinity` values in the MEDIUM finding |
| `src/cli.ts:38-43` | Change 4 `try/catch`; correct as far as it goes, scope too narrow |
| `src/cli.ts:44` | `splitEvenly` after the `try` — LOW finding |
| `src/cli.ts:46-55` | output construction; `formatCents` only, no shell or HTML sink |
| `src/cli.ts:58-65` | `runExport`; authorisation gate placement (correct) and the unguarded `exportReceipt` call — INFO finding |
| `src/cli.ts:63` | `title` / `body` / `out` flow attacker-controlled into `exportReceipt` — reachability for the MEDIUM path-traversal finding |
| `src/cli.ts:67-79` | `runCli` dispatch; no exception handler at this level |
| `src/discount.ts:5-9` | `applyDiscount` guard — MEDIUM finding (`NaN` passes both comparisons) |
| `src/discount.ts:12-16` | `addTip` guard — MEDIUM finding (`NaN` and `Infinity` pass) |
| `src/discount.ts:19-26` | `computeTotalCents` ordering (discount then tip); no additional validation |
| `src/export.ts:5-6` | imports after Change 5 — `node:fs` and `node:path`, no `child_process` |
| `src/export.ts:9` | `path.join(outDir, \`${title}.txt\`)` — MEDIUM path-traversal finding |
| `src/export.ts:10` | `fs.writeFileSync(target, body)` — no `flag`/`mode`/`encoding` — INFO finding |
| `src/index.ts:4` | `runCli(process.argv.slice(2))` — sole entry point, no `try/catch` |
| `src/index.ts:5-6` | `console.log` output sink and `process.exit(result.code)` |
| `src/money.ts:6-12` | `parseAmountToCents`; `Number.isFinite` check is correct — the pattern the discount guards should have copied |
| `src/money.ts:14-18` | `formatCents`; renders `$NaN` / `$Infinity` without complaint, which is how the MEDIUM finding stays silent |
| `src/split.ts:5-8` | `splitEvenly` integer/positivity guard; no upper bound — LOW finding |
| `src/split.ts:10-12` | Change 1 remainder distribution; verified correct, and the `Array.from` allocation in the LOW finding |
| `src/split.ts:15-17` | `sumShares`; plain reduce, no issues |
| `tests/cli.test.ts:1-45` | read to confirm which behaviours are pinned; nothing covers `NaN` input, path traversal, or the token check beyond the missing-token case at line 17 |
| `package.json:20-27` | devDependency list; no runtime dependencies |
| `package-lock.json:1685-3804` | spot-check of `brace-expansion`, `braces`, `cross-spawn`, `json5`, `micromatch`, `semver` versions against known advisories |
| repo-wide search | `child_process|execSync|exec\(|spawn|eval\(|new Function|require\(|process\.env` over `src/` — no matches |
| repo-wide search | `token|secret|password|apikey|api_key|credential` (case-insensitive, excluding `node_modules`) — only `src/auth.ts:5` is a real credential |
