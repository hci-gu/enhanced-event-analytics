
# Overview
![image](assets/system-overview.png)

## Frontend
An authentication gate restores the backend-managed HttpOnly session before
mounting the workspace. Logged-out users see an Editorial email/password form;
public registration adds password confirmation and signs in immediately. Session
outages show retry feedback. Logout/session expiry clear workspace state and abort
active frontend requests. The history sidebar and toolbar search reopen the
signed-in user's completed analyses. `POST /analyses/search` combines title
keyword matches from PocketBase with cosine similarity on source embeddings
in LanceDB. The toolbar requests up to five suggestions after 600 ms. Submitting
opens `/search?q=...` with up to 25 ranked matches, and `/search` opens an empty form.
The TypeScript React homepage includes an event textbox and analysis submission. The browser calls
`POST /api/analyze-event/stream`; the development/preview proxy forwards this to the
backend's `/analyze-event/stream` using `VITE_API_URL`. Production requires the same proxy
rewrite. Shared colors are configurable in `frontend/src/colors.css`.
All three screens use the approved Editorial design: ivory surfaces, terracotta
accents, serif headings, thin borders and a persistent header with search and Sidor
navigation. Crimson Pro and Switzer load from font services with local fallbacks.
The top-right menu switches between Hem, Status and Sammanfattning. Status is
available after submission; Sammanfattning requires a successful analysis.
Navigation preserves the current analysis and any active request. Returning Home
allows a replacement submission after processing finishes. The active analysis and
one historical view are kept independently in memory. Completion opens the summary automatically only when Status is
selected, and completed Status remains accessible through the menu.

Submission immediately opens a status screen with registry-ordered expandable
workflow rows in one scrolling panel. Queued rows are greyed out, the current row
shows a subtle activity pulse and visible status text; completed rows show a checkmark with predicted tags. Only
completed rows expand, showing matched categories and verified supporting quotes.
A thin progress bar and completed/total count below the workflow list disappear on successful completion;
failures retain partial results and mark unrun workflows. Successful terminal
confirmation opens a summary showing unchanged original input on the left and
shared expandable workflow widgets on the right in a second content column.
Collapsed groups show their category names. Ny analys clears the composer and
focuses it while retaining completed results in the menu until a new submission.
Exact supporting quotes highlight all
occurrences; overlapping passages retain all associations.
Each workflow header has an unlabeled highlight switch, enabled by default and
available while collapsed. Disabled workflows leave other overlapping colors intact.
Activating a result quote scrolls its first occurrence to roughly 25% down the text
viewport, within scroll limits, even when its workflow highlights are off.
Hover/focus connects passages and workflows in both directions; click/tap pins selection, Escape clears
it. Text/results scroll independently and stack on mobile. Drafts and the selected
view are in memory; completed persisted analyses remain accessible after refresh.
The animated, collapsible timeline sidebar initially retrieves five completed
analyses with `GET /analyses`; `Visa fler` appends 20 using a stable cursor over
`created DESC, id DESC`. Days and times display in the browser's local timezone.
`GET /analyses/{analysis_id}` restores the immutable source, evidence, category
results, date output and finish time without inference. Background completion
refreshes the list while preserving the open historical view and current draft.
Narrow windows use an overlay; hidden history is inert and reduced motion disables
the transition. Storage failures are retryable and session expiry clears history.
The title text is initially absent, with its heading area reserved to keep other
widgets in place. A background title step replaces the former UUID
heading once finished; both analysis and summary screens use the generated title.
It has no status row or contribution to category progress.

## Backend
The context resource manifest in `backend/resources/risk-catalogue.json` maps all
24 risk category IDs to unique PDFs, with a separate user guide and an
`auto_include_when_risks_present` flag (default `false`). Paths are relative to
`backend/resources/`. After risk classification, `risk_context.py` loads only the
selected PDFs with pypdf, preserving Swedish text, page numbers and source paths
in a request-local `AnalysisContext`. The guide is included once only when enabled
and at least one risk is classified. Loading failures leave an empty context with
an error and a warning while classification continues. Content is not sent to the
frontend, persisted, or placed on the shared model runtime. OCR and analysis using
the document content (including prompt injection) remain future work.

FastAPI exposes `POST /analyze-event`, accepting JSON with a non-empty `text`
string. It trims the text and currently returns
`{"status":"ok","title":"Händelserubrik","results":{"risks":[],"reach":[],"service":[],"properties":[],"protection":[]}}`.
Each workflow's list may contain zero, one, or multiple matches, each with `ID`
and display `name`. Invalid text returns HTTP 422.
Successful responses also include `embedding` and `embedding_error` fields.

The lifespan loads one generation runtime per server process into
`app.state.runtime`. `SERVING_ENGINE=transformers|vllm` defaults to Transformers;
`MODEL_ID` explicitly selects a Hugging Face model or local directory.
`MODEL_DEVICE=auto|cpu|cuda` selects the Transformers device. `/health` reports
the selected `serving_engine` alongside existing model metadata.
A configured `API_BASE_URL` takes precedence and selects an OpenAI-compatible
Chat Completions runtime for all generation calls. `MODEL_ID` identifies the
upstream model and `API_KEY` supplies optional bearer authentication. This mode
loads only the local embedding model and uses the upstream context limit.
When CUDA is selected, `from_pretrained()` places the entire LLM directly on
`cuda:0` using a fixed device map, without a later `.to()` call. The CUDA
dependency profile includes Accelerate. DEBUG weights timing includes CUDA
placement and synchronization; CPU retains a separate device-placement stage.
Each server worker loads its own model. Windows/Linux CPU and Linux-only CUDA
13.0 profiles are managed with uv extras; CUDA includes both serving engines.
Use one Uvicorn worker; see [backend setup](backend/README.md).

vLLM uses an embedded async Python engine, with internal worker processes and no
additional HTTP service. It requires Linux/CUDA and rejects explicit CPU selection.
For NVIDIA's Gemma 4 NVFP4 checkpoint it automatically detects saved quantization.
The engine runs on one GPU with TP=1, one simultaneous sequence, and 12,288 tokens
of context. Text-only loading disables multimodal inputs; eager execution avoids
CUDA graph memory overhead at a potential throughput cost.
`VLLM_GPU_MEMORY_UTILIZATION` defaults to 0.50 and accepts finite values in (0, 1].
Optional positive-integer `VLLM_KV_CACHE_MEMORY_BYTES` overrides automatic cache
sizing and the utilization budget. Neither setting enforces a hard limit on
total process or Spark unified memory. EmbeddingGemma loads first so its resident GPU memory is visible to
vLLM. Worker creation defaults to spawn, avoiding forks after CUDA initialization.
Workflow threads bridge synchronous generation to the engine's application event
loop, submitting chat-template token IDs with thinking disabled and greedy sampling.
The existing inference lock serializes both engines. Shutdown aborts active vLLM
requests and stops its workers; startup failures release initialized resources.
Spark ARM64 dependency resolution and mocked tests do not verify NVFP4 kernels
or real-model classification quality.

Startup additionally loads text-only `google/embeddinggemma-2` using Transformers
5.19+, with audio and vision towers disabled, onto the same resolved device as
the LLM. Both models are required for startup. Embeddings use bfloat16 on
compatible CUDA hardware, otherwise float32. INFO logs record embedding model
load start and completion with duration, model ID, device, and dtype. DEBUG logs
record full/embedded token counts, truncation, embedding duration, and status;
CUDA timing synchronization is enabled only at DEBUG. Input text and vectors
are not logged.

`POST /embed-event` accepts the same text payload and returns a normalized
768-dimensional document embedding with model/task/dimension metadata, token
counts, and a truncation flag. The document prefix is `title: none | text: `;
no generated title is needed. Inputs are right-truncated to 8192 tokens including
prefix and special tokens. Attention-mask-aware mean pooling of projected token
representations and L2 normalization run in float32. Invalid vectors or inference
failures return 502. Query and other embedding tasks remain future work.

Both analysis endpoints submit embedding work before title generation to a
lifespan-managed single-worker executor. Its separate model lock allows overlap
with LLM inference while serializing embeddings. JSON responses and the existing
`analysis_completed` stream payload return the vector only at completion, with
`embedding_error: null`. Embedding failures preserve successful classification
with `embedding: null` and a structured 502 embedding error. Analysis failures
retain existing terminal behavior. Queued embedding work is cancelled on failure
or stream closure; running inference may finish and still persist its vector.
Shutdown waits for active embedding work before releasing the runtimes.
The frontend accepts but does not retain these additional fields. Clustering and
graph storage remain future work.

LanceDB runs inside the backend process alongside local PocketBase. Startup opens
the database before loading models and fails on invalid storage or table schema;
shutdown releases it after embedding workers and callbacks finish. The optional
`LANCEDB_STORAGE_PATH` uses process environment over `backend/.env`; absent/blank
defaults to repository-root `./data/vectordb/`. Relative overrides also resolve
against the repository root; only local paths are accepted. The directory is
created automatically and the default is ignored by Git.

`analysis_embeddings` stores exactly a non-null 768-dimensional float32 `vector`,
verified `created_by`, and UUID `analysis_id`. Text/results stay in PocketBase.
Successful analysis embeddings are merged idempotently by UUID with immutable
ownership, even when classification fails or the stream disconnects. Failed
PocketBase initial creates skip vector storage. `/embed-event` does not persist.
Runtime vector write failures are logged without altering generation status or
API responses; the two databases have no atomic transaction, retry queue or
historical backfill. The table is dedicated to the current EmbeddingGemma2
document model; changing models requires explicit migration/separation.

LanceDB prefilters `created_by` before exact cosine search and returns analysis IDs
and distances. The endpoint joins these hits to the signed-in user's completed
PocketBase records and combines their title and similarity scores. Back up both
databases together with their writers stopped or coordinated
filesystem snapshots; see [storage setup](backend/README.md#lancedb-vector-storage).

`workflows.py` defines independent workflow functions and the `WORKFLOWS` registry.
After the five registered category workflows, an optional `extract_dates` step uses
the `Datum` status row and standard workflow start/completion events, while
remaining outside category predictions. It counts toward status progress; the
active row scrolls into view. Date errors mark that row failed without preventing
successful terminal completion and summary navigation. The step uses
the same inference engine and lock with a separate Swedish prompt (1024 output
tokens). It extracts original publication and one primary event interval, preserving
date-only/minute precision and verified exact source quotes. Relative event dates
are anchored to publication, never the injected analysis clock. A separate rough
duration hint never creates calendar endpoints. Ongoing events can have an open
end; missing information remains null. The clock is captured with Python datetime
as `Datumet är YYYY:MM:DD HH:MM`, using startup-validated `ANALYSIS_TIMEZONE`
(default `Europe/Stockholm`, with tzdata for Windows). Structured output retries
use `RETRY_LIMIT`; extraction errors are nonfatal. Both endpoints return top-level
`dates` and `dates_error` (in stream completion for SSE). They are stored in optional
PocketBase Analysis JSON fields separately from category predictions; existing
records need no backfill. The frontend retains valid date results from completion
and displays a selectable `Tidslinje` below summary category cards, with source
quotes and a separate rough duration hint. Empty/invalid/failed date extraction
hides it. The analysis reference is recorded once on successful stream completion
in the browser and retained across navigation; source dates preserve their original
calendar/time precision without timezone conversion.
Format/evidence validation does not establish real-model interpretation quality.

An optional location step follows dates. `DISABLE_DATE_WORKFLOW` and
`DISABLE_LOCATION_WORKFLOW` default to false and are loaded after python-dotenv,
with process variables taking precedence. Disabled steps make no inference or
provider calls and have no progress row. Location extraction uses the same model
and lock, a separate Swedish prompt (4096 output tokens), and verified exact quotes.
Event sites precede affected areas and directly relevant context; duplicate places
merge roles and evidence. Sweden permits facility/street/city/region precision,
with explicitly supported city/region fallbacks. Foreign results use country or
continent representative points. Geoapify supplies all coordinates; the model
supplies only place queries/context, never coordinates or full articles to the API.
Country constraints are enforced and automatic IP bias disabled. The highest-ranked
valid provider match is retained with confidence and provider/source attribution.
Unresolved mentions retain null coordinates. Per-analysis request caching, a
20-query/lookup budget, process-wide 200 ms spacing, and 10-second HTTP operation
timeouts bound provider work; there are no provider retries. Request logs redact
API keys. The key remains server-only.

`location` and `location_error` appear in JSON responses, workflow/analysis stream
completion, saved-detail responses and optional PocketBase JSON fields outside
category predictions. Errors are nonfatal and preserve partial locations and
category/date results. `[]` means a successful empty extraction; null means not
run or failed. The frontend retains only `Lokalisering` progress, with no result
card, metadata or provider errors. Historical dates/locations are restored
independently of current flags. Future location displays must include attribution.
A fixed `generate_title` step outside the registry runs before categorization,
using a separate Swedish prompt and the shared model. It generates a factual
title, strips surrounding quotes/whitespace and validates 1–10 words using Pydantic,
without truncation. Overlong titles use the fallback. Generation allows
64 output tokens. Inference failure or unusable output logs a warning and falls
back to `Händelseanalys` without retrying; 413/503 errors still stop analysis.
The risk, reach, service, properties, and protection workflows each use their own Swedish system prompt
and the matching category file in `backend/schemas/`. Each evaluates all of its
IDs and descriptions in one Gemma generation call, reusing the same processor and
model instance. Properties selects supported characteristics of the event's
development; assessment examples guide category selection without adding output
fields. Protection selects affected or explicitly threatened protection values.
Both use the existing category and evidence result format. The registry runs
risks, reach, service, properties, then protection and combines their results. Definitions
are validated once at startup; returned IDs are validated and mapped to display
names. Each categorization call also returns supporting quotes; only nonblank exact
substrings are retained and deduplicated. Invalid evidence is logged and omitted,
while valid categories remain available. Quote presence does not establish factual
or classification accuracy. A shared runtime lock serializes model access across requests and workflows.
Inputs exceeding 8192 tokens return HTTP 413; invalid model output or inference
failures return HTTP 502; unsupported model runtimes return HTTP 503.

`POST /analyze-event/stream` uses the same validation and execution but streams
`analysis_started`, `title_completed`, `workflow_started`, `workflow_completed`, and terminal
`analysis_completed` or `workflow_failed` events. Streaming inference runs in a
worker thread; errors after headers are sent are stream events. The frontend consumes
these updates through fetch. Production proxies must avoid buffering and allow
long inference timeouts. Stream matches include `evidence: string[]`; the original
JSON endpoint excludes evidence and adds a top-level title. Categorization allows 4096
output tokens to accommodate quotes, keeping the existing 8192 input-token limit.

Each validated request keeps a fresh UUID v4 in logs and the `X-Analysis-ID`
header, also included as `analysis_id` in stream metadata. Titles are display
metadata and do not replace this identifier. UUIDs, titles, trimmed original text,
and partial workflow predictions including evidence are persisted to PocketBase
using the verified user's refreshed auth token on each write. No backend superuser
token is configured. A shared HTTP client without default authorization connects to
`http://127.0.0.1:8090` by default, probes health at startup and on `/health`, and
closes after embedding workers at shutdown. PocketBase outages do not stop startup
or model health. Inference endpoints require a users session verified through
PocketBase; verification outages return 503. Health exposes separate availability
via `pocketbase_available`; write permissions are checked per user/request rather
than claimed by a public readiness flag. Auth login/register/session/logout endpoints
proxy PocketBase and use HttpOnly SameSite=Lax cookies, seven-day sessions,
configurable Secure cookies, and an exact Origin allowlist for state-changing requests.
New analysis records contain the verified `created_by` user relation.
Registration is forwarded without authentication under the users create rule.
PocketBase must remain private: the Go server rejects non-loopback listener IPs
and direct HTTPS mode, Python accepts only a loopback HTTP PocketBase URL, and
the public same-origin proxy exposes only frontend/Python. User-token result
writes rely on this isolation; local callers with that token share its permissions.
Writes are best effort, with INFO success logs and warnings on failure; failed
creates are not retried and failed final updates have no durable retry queue.

The evidence-linked summary and LLM title generation milestones are implemented.
A sidebar to switch between completed event analyses is implemented. A versioned PocketBase Analysis collection exists,
and backend record writes are implemented;
the diagram below describes the intended architecture.

![backend](assets/system-backend.png)

## Pocketbase
Data layer using Pocketbase, serving using Go. 

Collections
- users (default auth collection reused; required unique email, password login,
  minimum eight-character passwords and seven-day auth tokens; registration
  allowed, other record APIs locked)
- Events (event_id, group_id: nullable, text)
- Analysis (`analysis_id`: unique backend UUID v4, `status`: Processing/Failed/Complete,
  optional single `created_by` relation to users, indexed with created; legacy
  records remain unattributed and user deletion does not cascade-delete analyses,
  independent `embedding_status`: Processing/Failed/Complete, required `original_text`,
  `title`, `predictions`: workflow-keyed JSON including evidence, `error`: failure JSON,
  optional `dates`, `dates_error`, `location` and `location_error`: extraction output and nonfatal error JSON,
  automatic `created`/`updated` timestamps, optional `finished_at` for the category
  analysis terminal time). Owner-attributed creation/update is allowed; creator,
  UUID and source text cannot be changed through the API. Owner-scoped reads of
  Complete records are enabled; deletion stays locked. Legacy unattributed records
  remain unreadable. Python exposes only authenticated list/UUID-detail reads.
  Backend persistence marks Failed if any category workflow fails and retains
  completed predictions; embedding failures are tracked separately. See
  [PocketBase schema and lifecycle](pocketbase/README.md).
