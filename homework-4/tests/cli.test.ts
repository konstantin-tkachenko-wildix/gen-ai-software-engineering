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
});
