/**
 * Writes a receipt to disk so it can be filed with the day's takings.
 */

import * as fs from 'node:fs';
import * as path from 'node:path';

export function exportReceipt(title: string, body: string, outDir: string): string {
  const target = path.join(outDir, `${title}.txt`);
  fs.writeFileSync(target, body);
  return target;
}
