import { useEffect, useState } from 'react'
import { SessionExpiredError } from './auth'
import { searchAnalyses } from './history'
import type { HistoryEntry } from './history'
import SearchWidget from './SearchWidget'
import './SearchPage.css'

const PAGE_RESULT_LIMIT = 25
const formatDate = new Intl.DateTimeFormat('sv-SE', { dateStyle: 'medium' })
type SearchActions = { onOpen: (analysisId: string) => void; onSessionExpired: () => void }
type Results = { status: 'loading' | 'error' } | { status: 'complete'; items: HistoryEntry[] }

function SearchMatches({ query, openingId, onOpen, onSessionExpired }: SearchActions & {
  query: string; openingId: string | null
}) {
  const [results, setResults] = useState<Results>({ status: 'loading' })

  useEffect(() => {
    const controller = new AbortController()
    // Let effect cleanup cancel the request before it starts during development replay.
    queueMicrotask(() => {
      if (controller.signal.aborted) return
      void searchAnalyses(query, controller.signal, PAGE_RESULT_LIMIT).then((items) => {
        if (!controller.signal.aborted) setResults({ status: 'complete', items })
      }).catch((error: unknown) => {
        if (controller.signal.aborted) return
        if (error instanceof SessionExpiredError) onSessionExpired()
        else setResults({ status: 'error' })
      })
    })
    return () => controller.abort()
  }, [query, onSessionExpired])

  const items = results.status === 'complete' ? results.items : []
  const message = results.status === 'loading' ? 'Söker…'
    : results.status === 'error' ? 'Sökningen misslyckades. Försök igen.'
      : items.length ? `Antal sökresultat: ${items.length}` : 'inga sökresultat hittades'

  return <div className="search-page-results">
    <p role="status" className={items.length ? 'visually-hidden' : 'search-page-message'}>{message}</p>
    {items.length > 0 && <ol aria-label="Sökresultat">
      {items.map((item) => <li key={item.analysisId}>
        <button type="button" disabled={openingId === item.analysisId} onClick={() => onOpen(item.analysisId)}>
          <span>{item.title}</span>
          <time dateTime={item.createdAt}>{formatDate.format(new Date(item.createdAt))}</time>
        </button>
      </li>)}
    </ol>}
  </div>
}

export default function SearchPage({ query, revision, openingId, onSearch, onOpen, onSessionExpired }: SearchActions & {
  query: string; revision: number; openingId: string | null; onSearch: (query: string) => void
}) {
  return <section className="search-page" data-has-query={Boolean(query)} aria-labelledby="search-page-title">
    <h1 id="search-page-title">{query ? 'Sökresultat' : 'Sök händelser'}</h1>
    <SearchWidget initialQuery={query} autoFocus onSearch={onSearch} onOpen={onOpen} onSessionExpired={onSessionExpired} />
    {query && <SearchMatches key={revision} query={query} openingId={openingId} onOpen={onOpen} onSessionExpired={onSessionExpired} />}
  </section>
}
