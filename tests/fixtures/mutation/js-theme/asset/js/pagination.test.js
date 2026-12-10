import { describe, expect, it } from 'vitest';
import { clampPage, pageCount, safeHref } from './pagination.js';

// Deliberately weak: every line runs, the boundaries are not asserted.
describe('pagination helpers', () => {
  it('counts pages', () => {
    expect(pageCount(100, 10)).toBe(10);
  });

  it('keeps a valid page', () => {
    expect(clampPage(2, 100, 10)).toBe(2);
  });

  it('allows a normal link', () => {
    expect(safeHref('https://example.org/a')).toBe('https://example.org/a');
  });

  it('rejects a missing link', () => {
    expect(safeHref(undefined)).toBe('#');
  });
});
