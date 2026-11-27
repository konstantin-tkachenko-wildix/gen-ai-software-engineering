import { exportReceipt } from '../src/export';
import * as fs from 'node:fs';
import * as path from 'node:path';
import * as os from 'node:os';

describe('exportReceipt', () => {
  let tmpDir: string;

  beforeEach(() => {
    // Create a temporary directory for test files
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'export-test-'));
  });

  afterEach(() => {
    // Clean up temporary directory
    if (fs.existsSync(tmpDir)) {
      const files = fs.readdirSync(tmpDir);
      for (const file of files) {
        fs.unlinkSync(path.join(tmpDir, file));
      }
      fs.rmdirSync(tmpDir);
    }
  });

  it('writes a receipt to disk with a simple title', () => {
    const target = exportReceipt('receipt', 'Test receipt content', tmpDir);
    expect(target).toContain('receipt.txt');
    expect(fs.existsSync(target)).toBe(true);
    expect(fs.readFileSync(target, 'utf-8')).toBe('Test receipt content');
  });

  it('handles titles with spaces correctly', () => {
    // Regression test for Change 5: exportReceipt with spaces in filename
    // Old code using execSync would word-split the filename on spaces
    // fs.writeFileSync handles it correctly
    const target = exportReceipt('monday lunch', 'Receipt with spaces', tmpDir);
    expect(target).toContain('monday lunch.txt');
    expect(fs.existsSync(target)).toBe(true);
    const content = fs.readFileSync(target, 'utf-8');
    expect(content).toBe('Receipt with spaces');
  });

  it('handles multiple spaces in the title', () => {
    // Boundary test: multiple consecutive spaces
    const target = exportReceipt('lunch  meeting  notes', 'Content', tmpDir);
    expect(fs.existsSync(target)).toBe(true);
    expect(target).toContain('lunch  meeting  notes.txt');
  });

  it('writes special characters in the body without shell interpretation', () => {
    // Boundary test: special shell characters in body
    const body = 'Amount: $10.00; Total: $(10*2) | grep price > redirect';
    const target = exportReceipt('receipt', body, tmpDir);
    expect(fs.existsSync(target)).toBe(true);
    const content = fs.readFileSync(target, 'utf-8');
    expect(content).toBe(body);
  });
});
