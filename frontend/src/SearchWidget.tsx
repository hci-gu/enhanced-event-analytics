import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { SessionExpiredError } from './auth'
import { searchAnalyses } from './history'
import type { HistoryEntry } from './history'

type SearchState = { status: 'loading' | 'error' } | { status: 'complete'; items: HistoryEntry[] }
const SEARCH_DEBOUNCE_MS = 600

export default function SearchWidget({ initialQuery = '', autoFocus = false, onSearch, onOpen, onSessionExpired }: {
  initialQuery?: string; autoFocus?: boolean
  onSearch: (query: string) => void; onOpen: (analysisId: string) => void; onSessionExpired: () => void
}) {
  const [query, setQuery] = useState(initialQuery)
  const [result, setResult] = useState<SearchState | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const request = useRef<AbortController | null>(null)
  const timer = useRef<number | undefined>(undefined)

  useEffect(() => () => {
    window.clearTimeout(timer.current)
    request.current?.abort()
  }, [])

  function closeResults() {
    window.clearTimeout(timer.current)
    timer.current = undefined
    request.current?.abort()
    request.current = null
    setResult(null)
  }

  async function runSearch(text: string) {
    window.clearTimeout(timer.current)
    timer.current = undefined
    if (!text.trim() || request.current) return
    const controller = new AbortController()
    request.current = controller
    setResult({ status: 'loading' })
    try {
      const items = await searchAnalyses(text, controller.signal)
      if (!controller.signal.aborted) setResult({ status: 'complete', items })
    } catch (error) {
      if (controller.signal.aborted) return
      if (error instanceof SessionExpiredError) onSessionExpired()
      else setResult({ status: 'error' })
    } finally {
      if (request.current === controller) request.current = null
    }
  }

  function changeQuery(value: string) {
    closeResults()
    setQuery(value)
    if (value.trim()) {
      timer.current = window.setTimeout(() => void runSearch(value), SEARCH_DEBOUNCE_MS)
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const text = query.trim()
    if (!text) return
    closeResults()
    onSearch(text)
  }

  const items = result?.status === 'complete' ? result.items : []
  const message = result?.status === 'loading' ? 'Söker…'
    : result?.status === 'error' ? 'Sökningen misslyckades. Försök igen.'
      : result ? (items.length ? `Antal sökresultat: ${items.length}` : 'inga sökresultat hittades') : ''

  return (
    <div className="search-row" onBlur={(event) => {
      if (!event.currentTarget.contains(event.relatedTarget)) closeResults()
    }} onKeyDown={(event) => {
      if (event.key === 'Escape' && (result || timer.current !== undefined)) {
        event.preventDefault()
        inputRef.current?.focus()
        closeResults()
      }
    }}>
      <form className="search-widget" role="search" onSubmit={submit}>
        <button type="submit" className="search-submit" aria-label="Sök" disabled={!query.trim()}>
          <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <circle cx="10.5" cy="10.5" r="6.5" />
            <path d="m16 16 5 5" />
          </svg>
        </button>
        <input ref={inputRef} type="search" aria-label="Sök händelser" placeholder="Sök händelser…"
          autoFocus={autoFocus} value={query} maxLength={256} onChange={(event) => changeQuery(event.target.value)} />
      </form>
      <div className={result ? 'search-results' : 'visually-hidden'}>
        <p role="status" className={items.length ? 'visually-hidden' : 'search-message'}>{message}</p>
        {items.length > 0 && (
          <ol aria-label="Sökresultat">
            {items.map((item) => (
              <li key={item.analysisId}>
                <button type="button" onClick={() => {
                  inputRef.current?.focus()
                  closeResults()
                  onOpen(item.analysisId)
                }}>{item.title}</button>
              </li>
            ))}
          </ol>
        )}
      </div>
    </div>
  )
}
