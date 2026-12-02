import type { Level, LevelName } from '../api/types';

export const LEVEL_NAMES: LevelName[] = ['normal', 'watch', 'warning'];

export interface LevelStyle {
  name: LevelName;
  label: string;
  color: string; // stroke / text colour
  fill: string; // map fill
  tint: string; // soft background
  text: string; // text colour on tint (AA contrast)
  fillOpacity: number;
  dash?: string;
}

export const LEVEL_STYLES: Record<LevelName, LevelStyle> = {
  normal: { name: 'normal', label: 'Normal', color: '#1E6B3A', fill: '#6FAE84', tint: '#E3F1E6', text: '#155029', fillOpacity: 0.45 },
  watch: { name: 'watch', label: 'Watch', color: '#F57C20', fill: '#F9A15B', tint: '#FDE8D3', text: '#8F4308', fillOpacity: 0.6 },
  warning: { name: 'warning', label: 'Warning', color: '#D84315', fill: '#D84315', tint: '#FBDDD2', text: '#8E2A0B', fillOpacity: 0.72 },
};

export function levelName(level: number | null | undefined): LevelName {
  return level === 2 ? 'warning' : level === 1 ? 'watch' : 'normal';
}
export function levelStyle(level: number | LevelName | null | undefined): LevelStyle {
  if (typeof level === 'string') return LEVEL_STYLES[level] ?? LEVEL_STYLES.normal;
  return LEVEL_STYLES[levelName(level)];
}
export function toLevel(name: LevelName): Level {
  return name === 'warning' ? 2 : name === 'watch' ? 1 : 0;
}

/** Classify a probability against API thresholds (display helper only; the API decides alerts). */
export function levelFromProbability(p: number | null | undefined, t: { watch: number; warning: number }): LevelName {
  if (p == null || Number.isNaN(p)) return 'normal';
  if (p >= t.warning) return 'warning';
  if (p >= t.watch) return 'watch';
  return 'normal';
}

export const MODE_INFO: Record<string, { label: string; short: string; text: string }> = {
  full: { label: 'Full model', short: 'Full', text: 'Hindcast-forecast LSTM, runoff anomaly and calibrated event head.' },
  rainfall_only: { label: 'Rainfall-only model', short: 'Rainfall-only', text: 'Logistic model on rainfall features. Used when hydrological state is unavailable.' },
  rule: { label: 'Rule-based fallback', short: 'Rule', text: 'IMD rainfall-category rule. Coarser, no learned probabilities.' },
};
export function modeLabel(mode: string | null | undefined): string {
  return (mode && MODE_INFO[mode]?.label) || 'Unknown mode';
}
