# Editorial analysis workspace

React and TypeScript workspace with Swedish labels. The toolbar searches saved
events. Analysera sends trimmed event text to the API and immediately opens a live
workflow status screen.

The entry screen first calls `GET /api/auth/session`. A verified session opens Hem;
401 opens the login form, and connection failures show a retry state without
mounting the workspace. Public registration signs in immediately; the Swedish
forms match the Editorial palette, typography and native keyboard controls.
Passwords/tokens are not stored in localStorage. Session cookies are managed by
the backend and remain HttpOnly. The authenticated toolbar includes Logga ut;
logout or a 401 from analysis unmounts the workspace, aborting the active stream
and clearing composer/search/results. Refresh restores login but not analysis state.
Password reset, email verification and OAuth remain future work.

After authentication, a single `GET /api/health` request checks the backend's
`/health` endpoint. Only an HTTP success with JSON `status: "ok"` passes.
Other statuses, invalid responses, network errors, and a 10-second timeout show
a dismissible error dialog. Close it with Stäng or Escape; reloading checks again.

## Development

Run from `frontend/` with pnpm:

```powershell
pnpm install
Copy-Item .env.example .env
pnpm dev
```

If `.env` already exists, rename its `API_URL` setting to `VITE_API_URL` and keep
the existing URL value. `VITE_API_URL` is the backend base URL, defaulting to
`http://127.0.0.1:8000`.
It is read by Vite from `.env` or the process environment (which takes precedence),
and configures the proxy. Vite also exposes `VITE_` settings to browser code;
use a public backend URL without credentials. Restart Vite after changing it.
Start the backend separately using the instructions in `../backend/README.md`.
Configure the backend's loopback `POCKETBASE_URL`, `AUTH_ALLOWED_ORIGINS` and
`AUTH_COOKIE_SECURE` as described there. All browser auth calls use `/api/auth/*`;
the same proxy forwards Cookie, Set-Cookie and Origin. Production needs one
same-origin HTTPS reverse proxy with those headers preserved. PocketBase user
session tokens must never be placed in `VITE_` settings. No superuser token is
needed; Python uses verified user sessions and PocketBase is private. Do not
forward any frontend/proxy path directly to PocketBase.

The browser posts `{ "text": "..." }` to `/api/analyze-event/stream`. Both `pnpm dev`
and `pnpm preview` proxy `/api/*` to `VITE_API_URL`, stripping the `/api` prefix.

## Colors and layout

The login, registration, home, status and summary screens implement the approved Superdesign Editorial
designs: ivory surfaces, terracotta accents, a subtle paper grid, serif headings,
thin rules and offset card borders. The header and Sidor dropdown remain available
on authenticated screens; login has only the brand header. Prototype example data and badges are not included in the app;
all workflow names, states, categories and evidence come from the analysis stream.
The application targets PC browsers. Narrow-window rules keep controls usable
when desktop windows are resized; phone layouts are not a product requirement.

Crimson Pro and Switzer are loaded through Google Fonts and Fontshare CSS imports
in `src/index.css`. Georgia and system sans fonts are used if those services are
unavailable. The font URLs contain no event or analysis data.

Edit `src/colors.css` to customize all shared colors. It contains primary,
page background, text, border, focus and feedback colors, plus separate
textbox, search, and button colors (including hover and disabled states).
Some widget colors reference the shared variables; replace those references with
color values if you want to customize widgets independently.
Layout styles live in `src/App.css`; global styles live in `src/index.css`.
Authentication styles live in `src/AuthScreen.css` and use the same shared tokens.
The event textbox has a generous minimum height and grows with newlines or wrapped
text up to 560px on desktop (400px on mobile). Longer text scrolls internally.
The home screen itself scrolls on short viewports so the submit action stays
reachable. Motion is disabled when the user requests reduced motion.

## Workflow status screen

The backend sends the ordered workflow catalog, starts, results, and a terminal
success/failure event using the stream contract in `../backend/README.md`.
The heading area starts empty and displays the Swedish title from `title_completed`
once available. The UUID stays in internal metadata. Workflow rows stay in registry
order in one scrolling panel. Queued rows are greyed out; the active row has a
subtle pulsing indicator and a visible Pågår label; completed rows have a checkmark
and predicted tags. Only completed rows
expand, showing categories and verified supporting quotes, or “Inga kategorier matchade.”
Tags wrap without truncation, and the allocated title area prevents layout jumps.

The thin progress bar below the scrolling rows counts completed workflows and
shows the completed/total count. It disappears
only after terminal success. Failures retain partial results and a static progress
bar; the active workflow fails and remaining workflows are marked “Ej körd.”
Stream interruption or invalid messages display an error without rerunning inference.
Successful terminal confirmation opens the evidence-linked summary only when
Status is selected; failures stay on Status. Refreshing returns to the homepage;
completed, successfully persisted analyses can be reopened from history.
Mobile rows wrap their tags below the workflow label.
New status/result colors are customizable in `src/colors.css`.
When enabled, the `Datum` row remains queued during categorization and shows Pågår while
date extraction runs. It counts toward workflow progress and is automatically
scrolled into view when active. It has no category tags or disclosure. A nonfatal
date error marks that row Misslyckades but still allows terminal success and the
normal transition from Status to Sammanfattning. The summary shows date results
only in the timeline, without a duplicate category card.

The optional `Lokalisering` row follows dates and shows only queued/running/finished
progress. It has no category tags, disclosure, highlight switch, location names,
coordinates, or provider errors. Even a nonfatal location error completes progress
and permits normal summary navigation. Location payloads are discarded by the UI;
saved analyses restore this row without treating locations as category predictions.
The summary contains no location card. Backend disable flags omit the respective
workflow from new progress catalogs; saved dates remain available independently.

## Evidence-linked summary

The summary keeps the generated title, shows expandable workflows on the left,
and displays the original input unchanged on the right. Results appear in the order
Verksamheter, Skyddsvärden, Räckvidd, Riskområden, Egenskaper, Tidslinje, followed
by any additional workflows in backend registry order.
Category names remain visible when result groups are collapsed. Ny analys returns
to an empty composer while preserving the completed result in the Sidor menu until
a new submission replaces it.
Each pane scrolls internally; narrow windows stack results above text.
When successful date extraction supplies at least one valid source/event date,
a `Tidslinje` widget appears after Egenskaper in the results pane.
It starts collapsed with its title and timeline visible. The title button toggles
the supporting quotes and rough duration; selecting any milestone also expands it,
including when reselecting the current milestone. Native buttons support keyboard use.
Expansion and collapse use the category cards' 180 ms ease-out height/fade timing;
reduced motion makes the change immediate. Collapsing content becomes inert immediately.
Known publication/start/end dates are selectable chronological milestones with
exact supporting quotes; missing dates are omitted and supported open ends show
`Tills vidare`. Date-only values keep their precision and source times are not
converted to another timezone. A separate rough duration hint is shown when present.
The analysis reference records the browser's reception of successful completion,
is retained in memory across navigation, and displays in the browser's local timezone.
Reopened analyses use their persisted finish time (or creation time for older records).
Its detail text is `Analystiden registreras av systemet [datum] kl. [tid].`
Missing, malformed, empty or failed date output hides the widget without failing
the category analysis. Refresh clears the current view and draft; history remains available.
Verified supporting quotes are highlighted at every exact occurrence. Overlapping
passages retain all category/workflow links and display workflow colors in bands.
Each workflow header has an unlabeled highlight slider, on by default and visible even
when collapsed, to independently show or hide its highlights. Overlapping passages
retain the colors of enabled workflows. Toggling does not expand/collapse the row.
The slider has a workflow-specific accessible name for screen readers.
Click a supporting quote (or activate it with Enter/Space) to scroll its first exact
occurrence to roughly 25% down the text pane (75% up from the bottom), within the available scroll range.
Quote navigation also works when that workflow's highlights are hidden and honors
reduced motion.
Edit `--evidence-risks-color`, `--evidence-reach-color`, `--evidence-service-color`,
`--evidence-protection-color` (orange for Skyddsvärden), and `--evidence-fallback-color`
in `src/colors.css` to customize them.
Each result-group label has a filled dot in its evidence color. Hover, keyboard
focus and linked evidence selection tint the card with a 45% blend of that color
over the card surface. The dot remains at full strength.

The Sidor dropdown fades and slides in and out; closed navigation is inert so its
links cannot receive focus during the closing transition. Completed workflow
disclosures expand/collapse over 180ms, including when activated by keyboard.
Both transitions honor reduced motion.

Hover or focus a passage to emphasize its workflows; hover or focus a workflow
to emphasize its passages. Click/tap either to pin selection; select it again or
press Escape to clear. Enter/Space selects keyboard-focused passages. Temporary
hover/focus takes precedence and leaving restores the pinned selection. Workflow
rows still expand normally. Categories with no verified quotes display
“Verifierat textstöd saknas.” Quotes are model-selected support: exact presence is
validated, but their reasoning and classification quality still need review.

## Navigation

The top-right menu offers Hem, Status and Sammanfattning on every page, beside
the search on every screen. Status is disabled until submission; Sammanfattning
requires successful completion. Returning Home preserves input/results and does
not interrupt an active stream. New submissions are blocked while processing;
afterward, submitting another event replaces the previous analysis. Completed
Status can be revisited without redirecting automatically.
The dropdown closes after selection, outside click or Escape. Tab, arrow keys,
Home and End support keyboard navigation, skipping disabled entries.

## Analysis history

The left sidebar loads the signed-in user's five most recent completed analyses.
It groups creation times by local calendar day and shows a time column, title and
Klar status. `Visa fler` appends up to 20 older results inside the independently
scrollable panel. Stable cursor pagination avoids duplicates when new analyses arrive.
Failed, processing, unattributed and other users' analyses are excluded.

The panel toggle sits at its top right while open and at the main area's top left
while closed. Expansion/collapse animates over 300 ms; reduced motion is immediate,
and the closed panel is inert. Narrow windows use an overlay, initially closed;
selecting a result closes the overlay. Escape from within the panel also closes it.

Selecting history fetches the saved source, category predictions, exact evidence,
date output and finish time through `GET /api/analyses/{analysis_id}`. No inference
is performed. The current draft and active stream remain intact; returning Home
restores them, and its Sidor menu exposes the active analysis again. Background
completion refreshes the history but does not replace an open historical result.
List/detail requests are abortable, time out after ten seconds and use no-store.
Loading failures preserve the current result; session expiry clears the workspace.
History is limited to records successfully saved by the backend's best-effort writer.

Type a query in `Sök händelser`. Search starts 600 ms after the last edit.
The search box shows up to five suggestions. Press Enter or click the magnifying
glass to open `/search?q=...` with up to 25 ranked results. Open `/search` directly
or choose `Sök händelser` in the page menu to start with an empty search box.
Both views use `POST /api/analyses/search`. Selecting a match opens its saved
summary. An empty response shows `inga sökresultat hittades`.

## Verification and production

```powershell
pnpm lint
pnpm build
pnpm test
pnpm preview
```

With a locally available Playwright package and Chromium or Edge, run the browser
smoke check after `pnpm build`:

```powershell
node tests/browser-smoke.mjs '<path-to-playwright-package>'
node tests/auth-browser-smoke.mjs '<path-to-playwright-package>'
node tests/history-browser-smoke.mjs '<path-to-playwright-package>'
```

It serves the production build on a temporary local port with a mocked streaming
API. Desktop/mobile checks cover dropdown keyboard/dismissal behavior, retained
results, completion navigation, replacement submissions, stable title placement,
tags, quotes, evidence selection and scrolling. Screenshots are written to a
temporary directory reported by the command. It does not contact the backend or
load a model.
The authentication smoke check covers login errors, registration and confirmation,
session restoration, account-created/login-failed handling, retry after outages,
session expiry, logout during an active stream, cleared workspace state, and
keyboard focus at desktop and narrow widths. It uses mocked auth/analysis APIs.
The history smoke check covers search debouncing, the results page and direct
URLs, ranking order, empty feedback, opening a match, five/20 history pagination, restored evidence/dates, panel
animation/focus/scroll, draft preservation, concurrent inference navigation,
retry after outages and session expiry at desktop and narrow widths. All APIs are mocked.

API tests use Node's built-in test runner and TypeScript support (Node 22.18+).
They verify request payloads, health checks, fragmented streams, workflow state,
terminal progress, failure handling, and unbuffered development/preview proxy
forwarding against a temporary local mock backend.
Screen markup tests compile TSX in memory with the existing TypeScript dependency
and use React server rendering to verify spinner states, collapsed result rows,
and the removal of the progress bar. They do not replace visual browser checks.
Evidence tests cover exact text preservation, Unicode, repeated and overlapping
quotes, stream validation, and selection state. Summary markup tests cover
accessible highlights, registry order, missing evidence, and safe text rendering.
Run `pnpm build` before `pnpm test` so preview has a production build to serve.

For manual verification, check desktop/mobile layouts and keyboard focus. Search
should start after typing pauses, and selecting a match should open the saved summary.
Blank event text must disable
Analysera. Verify immediate status-screen transition, sequential progress, matched
names, empty results, retained partial results after failure, hidden progress after
success, expandable rows and internal scrolling. Keyboard focus moves to the status
screen heading; details can be expanded by keyboard. Reduced motion stops spinner
animation while retaining the active workflow's text status. Verify Ny analys
clears the composer and leaves completed results accessible through the menu.
After terminal success, verify summary highlights in both directions, pinned
selection, Escape, keyboard Enter/Space, original whitespace, and independent
scrolling. Failures and premature disconnections must not open the summary.

Deploy `dist/` with a same-origin reverse proxy that forwards `/api/*` to the
backend and strips `/api`. Vite's proxy and `VITE_API_URL` do not configure a static
production host; configure the backend target in that host's reverse proxy.
Disable response buffering/caching for `/api/analyze-event/stream` and allow long
read timeouts for inference. The frontend does not apply the health check's 10-second
timeout to analysis. Do not automatically retry this POST request.
