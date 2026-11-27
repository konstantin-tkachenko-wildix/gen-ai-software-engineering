import { formatCents, parseAmountToCents } from './money';
import { splitEvenly, sumShares } from './split';
import { computeTotalCents } from './discount';
import { isAdmin } from './auth';
import { exportReceipt } from './export';

export interface CliResult {
  code: number;
  output: string;
}

const USAGE = [
  'receipt-split — split a restaurant bill',
  '',
  'Usage:',
  '  receipt-split split  --total <amount> --people <n> [--tip <pct>] [--discount <pct>]',
  '  receipt-split export --title <name> --body <text> --out <dir> --token <token>',
].join('\n');

function parseFlags(argv: string[]): Record<string, string> {
  const flags: Record<string, string> = {};
  for (let i = 0; i < argv.length; i += 1) {
    const token = argv[i];
    if (token.startsWith('--')) {
      flags[token.slice(2)] = argv[i + 1] ?? '';
      i += 1;
    }
  }
  return flags;
}

function runSplit(flags: Record<string, string>): CliResult {
  const subtotalCents = parseAmountToCents(flags.total ?? '0');
  const people = Number(flags.people ?? '1');
  const tipPercent = Number(flags.tip ?? '0');
  const discountPercent = Number(flags.discount ?? '0');

  let totalCents: number;
  try {
    totalCents = computeTotalCents(subtotalCents, tipPercent, discountPercent);
  } catch (err) {
    return { code: 1, output: err instanceof Error ? err.message : String(err) };
  }
  const shares = splitEvenly(totalCents, people);

  const lines = [
    `Subtotal:  ${formatCents(subtotalCents)}`,
    `Discount:  ${discountPercent}%`,
    `Tip:       ${tipPercent}%`,
    `Total:     ${formatCents(totalCents)}`,
    `Per person (${people}): ${formatCents(shares[0])}`,
    `Shares sum to: ${formatCents(sumShares(shares))}`,
  ];

  return { code: 0, output: lines.join('\n') };
}

function runExport(flags: Record<string, string>): CliResult {
  if (!isAdmin(flags.token)) {
    return { code: 1, output: 'Forbidden: a valid admin token is required' };
  }

  const target = exportReceipt(flags.title ?? 'receipt', flags.body ?? '', flags.out ?? '.');
  return { code: 0, output: `Wrote ${target}` };
}

export function runCli(argv: string[]): CliResult {
  const [command, ...rest] = argv;
  const flags = parseFlags(rest);

  switch (command) {
    case 'split':
      return runSplit(flags);
    case 'export':
      return runExport(flags);
    default:
      return { code: command ? 1 : 0, output: USAGE };
  }
}
