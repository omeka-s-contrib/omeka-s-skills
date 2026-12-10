import { describe, expect, it } from 'vitest';
import { clampPage, pageCount, safeHref } from './pagination.js';

// Behaviour taken from the documented rules in pagination.js.
describe('pagination boundaries', () => {
  it('rounds a partial last page up', () => {
    expect(pageCount(101, 10)).toBe(11);
  });

  it('treats a page size below 1 as 1', () => {
    expect(pageCount(7, 0)).toBe(7);
    expect(pageCount(7, -5)).toBe(7);
  });

  it('keeps page 1 and the last page', () => {
    expect(clampPage(1, 100, 10)).toBe(1);
    expect(clampPage(10, 100, 10)).toBe(10);
  });

  it('clamps below 1 and above the last page', () => {
    expect(clampPage(0, 100, 10)).toBe(1);
    expect(clampPage(11, 100, 10)).toBe(10);
  });

  it('always has at least one page, even with no items', () => {
    expect(clampPage(5, 0, 10)).toBe(1);
  });
});

describe('safeHref', () => {
  it.each([
    ['http://example.org', 'http://example.org'],
    ['HTTPS://EXAMPLE.ORG', 'HTTPS://EXAMPLE.ORG'],
    ['/relative/path', '/relative/path'],
    ['  /padded  ', '/padded'],
  ])('allows %s', (input, expected) => {
    expect(safeHref(input)).toBe(expected);
  });

  it.each(['javascript:alert(1)', ' javascript:alert(1)', 'data:text/html,x', 'ftp://example.org', ''])(
    'drops %j',
    (input) => {
      expect(safeHref(input)).toBe('#');
    },
  );

  it('drops non-strings', () => {
    expect(safeHref(42)).toBe('#');
    expect(safeHref(null)).toBe('#');
  });
});
