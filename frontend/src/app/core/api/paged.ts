/** Pagination envelope used by every list endpoint — see docs/api-contract.md. */

export const DEFAULT_PAGE_SIZE = 20;
export const MAX_PAGE_SIZE = 100;

export interface PageRequest {
  page?: number;
  pageSize?: number;
}

export interface PagedResult<T> {
  items: T[];
  page: number;
  pageSize: number;
  totalCount: number;
}

/** Slice an in-memory list the way the API will, so a mock and the real API feel the same. */
export function applyPaging<T>(all: readonly T[], request: PageRequest): PagedResult<T> {
  const page = Math.max(1, Math.trunc(request.page ?? 1));
  const requestedSize = request.pageSize ?? DEFAULT_PAGE_SIZE;
  const pageSize = Math.min(MAX_PAGE_SIZE, Math.max(1, Math.trunc(requestedSize)));
  const start = (page - 1) * pageSize;
  return {
    items: all.slice(start, start + pageSize),
    page,
    pageSize,
    totalCount: all.length,
  };
}
