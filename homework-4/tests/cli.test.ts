import { runCli } from '../src/cli';

describe('runCli', () => {
  it('prints usage when no command is given', () => {
    const result = runCli([]);
    expect(result.code).toBe(0);
    expect(result.output).toContain('receipt-split');
  });

  it('splits a bill evenly between four people', () => {
    const result = runCli(['split', '--total', '20.00', '--people', '4']);
    expect(result.code).toBe(0);
    expect(result.output).toContain('Per person (4): $5.00');
  });

  it('refuses to export without an admin token', () => {
    const result = runCli(['export', '--title', 'monday', '--out', '.']);
    expect(result.code).toBe(1);
    expect(result.output).toContain('Forbidden');
  });

  it('returns error code 1 when discount is out of range', () => {
    // Regression test for Change 4: CLI error handling for validation errors
    // Old code would throw an unhandled exception
    const result = runCli(['split', '--total', '20.00', '--people', '4', '--discount', '150']);
    expect(result.code).toBe(1);
    expect(result.output).toContain('discount must be between 0 and 100');
  });

  it('returns error code 1 when tip is negative', () => {
    // Regression test for Change 4: CLI error handling for negative tips
    // Old code would throw an unhandled exception
    const result = runCli(['split', '--total', '20.00', '--people', '4', '--tip', '-10']);
    expect(result.code).toBe(1);
    expect(result.output).toContain('tip must be 0 or positive');
  });

  it('splits a bill with non-evenly distributed shares', () => {
    // Test that Change 1 (non-exact split) works end-to-end through CLI
    const result = runCli(['split', '--total', '10.00', '--people', '3']);
    expect(result.code).toBe(0);
    // 1000 cents / 3 = base 333, remainder 1, so shares are [334, 333, 333] = 1000
    expect(result.output).toContain('Shares sum to: $10.00');
  });
});
