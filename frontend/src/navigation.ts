import type { AnalysisState } from './analysis'

export type Page = 'home' | 'status' | 'summary'
export type MenuPage = Page | 'search'

export function canNavigate(page: MenuPage, analysis: AnalysisState | null): boolean {
  return page === 'home' || page === 'search' || (page === 'status' ? analysis !== null : analysis?.status === 'completed')
}

export function searchQueryFromUrl({ pathname, search }: Pick<Location, 'pathname' | 'search'>): string | null {
  if (pathname !== '/search' && pathname !== '/search/') return null
  const params = new URLSearchParams(search)
  return (params.get('q') ?? params.get('') ?? '').trim()
}

export function searchUrl(query: string): string {
  return query ? `/search?${new URLSearchParams({ q: query })}` : '/search'
}

export function pageAfterUpdate(page: Page, previous: AnalysisState['status'], next: AnalysisState['status']): Page {
  return page === 'status' && previous !== 'completed' && next === 'completed' ? 'summary' : page
}

export function canSubmit(text: string, pending: boolean): boolean {
  return text.trim().length > 0 && !pending
}
