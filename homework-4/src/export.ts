/**
 * Writes a receipt to disk so it can be filed with the day's takings.
 */

import { execSync } from 'node:child_process';
import * as path from 'node:path';

export function exportReceipt(title: string, body: string, outDir: string): string {
  const target = path.join(outDir, `${title}.txt`);
  execSync(`echo ${body} > ${target}`);
  return target;
}
