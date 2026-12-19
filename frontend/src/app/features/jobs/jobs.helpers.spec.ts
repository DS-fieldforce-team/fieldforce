import { JobStatus } from '../../core/api/models';
import {
  DEFAULT_RANGE,
  EMPTY_FILTERS,
  filtersFromParams,
  formatRangeLabel,
  formatWhen,
  paramsFromFilters,
  rangeFromPreset,
} from './jobs.helpers';

describe('rangeFromPreset', () => {
  const MON_14 = new Date(2026, 11, 14); // Mon 14 Dec 2026

  it('today maps to a single-day range', () => {
    expect(rangeFromPreset('today', MON_14)).toEqual({ from: '2026-12-14', to: '2026-12-14' });
  });

  it('next7 spans the given day plus six', () => {
    expect(rangeFromPreset('next7', MON_14)).toEqual({ from: '2026-12-14', to: '2026-12-20' });
  });

  it('thisWeek anchors on Monday', () => {
    const wed = new Date(2026, 11, 16);
    expect(rangeFromPreset('thisWeek', wed)).toEqual({ from: '2026-12-14', to: '2026-12-20' });
  });

  it('all has no bounds', () => {
    expect(rangeFromPreset('all', MON_14)).toEqual({ from: null, to: null });
  });
});

describe('formatRangeLabel', () => {
  it('shows dash form across days', () => {
    expect(formatRangeLabel({ from: '2026-12-15', to: '2026-12-21' })).toBe('15 Dec – 21 Dec');
  });

  it('collapses single-day range', () => {
    expect(formatRangeLabel({ from: '2026-12-15', to: '2026-12-15' })).toBe('15 Dec');
  });

  it('shows "all dates" when both bounds are null', () => {
    expect(formatRangeLabel({ from: null, to: null })).toBe('all dates');
  });
});

describe('formatWhen', () => {
  it('formats same-day window', () => {
    expect(formatWhen('2026-12-14', '09:00:00', '10:00:00')).toBe('Mon 14 · 09:00–10:00');
  });
});

describe('filtersFromParams / paramsFromFilters', () => {
  it('ignores unknown presets and uses the default', () => {
    expect(filtersFromParams({ range: 'bogus' }).range).toBe(DEFAULT_RANGE);
  });

  it('round-trips a non-default state', () => {
    const state = {
      ...EMPTY_FILTERS,
      q: 'pump',
      range: 'thisMonth' as const,
      status: JobStatus.Assigned,
      assignedTo: 5,
      unassigned: false,
      page: 3,
    };
    const roundTripped = filtersFromParams(
      paramsFromFilters(state) as Record<string, string | null>,
    );
    expect(roundTripped).toEqual(state);
  });

  it('omits default values from the url', () => {
    expect(paramsFromFilters(EMPTY_FILTERS)).toEqual({
      q: null,
      range: null,
      status: null,
      assignedTo: null,
      page: null,
    });
  });

  it('represents the Unassigned filter as the literal "unassigned"', () => {
    expect(paramsFromFilters({ ...EMPTY_FILTERS, unassigned: true })['assignedTo']).toBe(
      'unassigned',
    );
    expect(filtersFromParams({ assignedTo: 'unassigned' })).toMatchObject({
      unassigned: true,
      assignedTo: null,
    });
  });
});
