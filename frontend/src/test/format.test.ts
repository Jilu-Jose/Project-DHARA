import { describe, expect, it } from 'vitest';
import { formatIST, formatPct, formatPctRange, formatNum, truncateHash, formatPlainDate, formatCompleteness, smsSegments } from '../lib/format';
import { levelFromProbability, levelName, levelStyle, toLevel } from '../lib/levels';

describe('format helpers', () => {
  it('formats UTC to IST', () => {
    expect(formatIST('2026-07-14T08:30:00Z')).toBe('14 Jul 2026, 14:00 IST');
  });
  it('handles null', () => {
    expect(formatIST(null)).toBe('n/a');
    expect(formatPct(null)).toBe('n/a');
    expect(formatNum(undefined)).toBe('n/a');
    expect(formatPctRange(0.1, null)).toBe('n/a');
  });
  it('formats percentages and ranges', () => {
    expect(formatPct(0.444)).toBe('44%');
    expect(formatPctRange(0.38, 0.51)).toBe('38% - 51%');
    expect(formatCompleteness(0.98)).toBe('98.0%');
  });
  it('formats plain dates without shifting', () => {
    expect(formatPlainDate('2026-07-15')).toMatch(/15 Jul,? 2026/);
  });
  it('truncates hashes', () => {
    expect(truncateHash('a'.repeat(64), 8)).toBe('aaaaaaaa...aaaaaa');
    expect(truncateHash(null)).toBe('-');
  });
  it('detects unicode sms', () => {
    expect(smsSegments('hello').unicode).toBe(false);
    expect(smsSegments('नमस्ते').unicode).toBe(true);
  });
});

describe('level helpers', () => {
  it('maps numbers to names', () => {
    expect(levelName(0)).toBe('normal'); expect(levelName(1)).toBe('watch'); expect(levelName(2)).toBe('warning');
    expect(toLevel('warning')).toBe(2);
  });
  it('uses theme colours only', () => {
    expect(levelStyle(0).color).toBe('#1E6B3A'); expect(levelStyle(1).color).toBe('#F57C20'); expect(levelStyle(2).color).toBe('#D84315');
  });
  it('classifies by threshold', () => {
    const t = { watch: 0.25, warning: 0.5 };
    expect(levelFromProbability(0.1, t)).toBe('normal'); expect(levelFromProbability(0.25, t)).toBe('watch'); expect(levelFromProbability(0.7, t)).toBe('warning'); expect(levelFromProbability(null, t)).toBe('normal');
  });
});
