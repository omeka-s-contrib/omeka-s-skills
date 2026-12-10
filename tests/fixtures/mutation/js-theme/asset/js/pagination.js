/** Pure helpers used by the theme's browse pages. */

/** Number of pages needed for `total` items. A page size below 1 falls back to 1. */
export function pageCount(total, perPage) {
  const size = perPage < 1 ? 1 : perPage;
  return Math.ceil(total / size);
}

/** Clamp a requested page into 1..pageCount (at least 1). */
export function clampPage(page, total, perPage) {
  const last = Math.max(1, pageCount(total, perPage));
  if (page < 1) {
    return 1;
  }
  if (page > last) {
    return last;
  }
  return page;
}

/** Only http(s) and relative URLs may be used as a link target; everything else is dropped. */
export function safeHref(url) {
  if (typeof url !== 'string') {
    return '#';
  }
  const trimmed = url.trim();
  if (/^(https?:\/\/|\/)/i.test(trimmed)) {
    return trimmed;
  }
  return '#';
}
