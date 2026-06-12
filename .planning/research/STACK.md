# Technology Stack

**Project:** Staff Domain Mid-Market Enterprise Outreach Automation
**Researched:** 2026-06-12
**Confidence:** HIGH (all versions verified against PyPI and official docs)

---

## Recommended Stack

### Runtime

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| Python | 3.12.x | Script runtime for all pipeline steps | Constrained by PROJECT.md. 3.12 is LTS-stable, pre-installed on `ubuntu-latest` (Ubuntu 24.04), and supported by every dependency in this stack. Do NOT use 3.13/3.14 — all three SDKs (hubspot, anthropic, tenacity) require verification against newer CPython, and ubuntu-latest may not pre-install them. |
| ubuntu-latest | Ubuntu 24.04 LTS | GitHub Actions runner | GitHub migrated `ubuntu-latest` to 24.04 in late 2024. No action required — just pin `ubuntu-latest` and avoid any `apt` packages that were removed between 22.04 and 24.04. |

### GitHub Actions Actions

| Action | Version | Purpose | Why |
|--------|---------|---------|-----|
| `actions/checkout` | `v4` | Checkout repo at run start | v4 is current; v3 is deprecated. Required before any `working-directory` reference resolves. |
| `actions/setup-python` | `v6` | Install Python 3.12, cache pip | v6 released 2026-01-22 (node24 runtime). v5 still works but v6 is current. Use `cache: 'pip'` to hash `requirements.txt` and restore pip's global cache directory. |
| `actions/upload-artifact` | `v4` | Upload `campaign_output.json` and `failed_contacts.json` | v4 mandatory since v1/v2/v3 artifact service was sunset 2025-02-01. Artifacts are now immutable — each upload must use a unique name. |

### Python Dependencies

| Library | Pin | Purpose | Why |
|---------|-----|---------|-----|
| `hubspot-api-client` | `>=12.0.0,<13` | HubSpot CRM read/write (contacts v3, engagements v1) | v12.0.0 released 2025-05-07 is the current stable release. Upper-bound `<13` prevents silent breaking changes from the next major (v12 had batch input model renames and removed `merge_api` clients). Use `access_token=` init — `hapikey` was removed in v5.1.0. |
| `anthropic` | `>=0.109.0,<1` | Claude API: message creation, prompt caching | v0.109.1 released 2026-06-09 is current. The `cache_control` system-prompt pattern is stable since v0.40. Upper-bound `<1` prevents a hypothetical v1 breaking change. Pass `max_retries=0` on init to prevent the SDK's built-in 2-retry behaviour stacking with tenacity. |
| `tenacity` | `>=9.1.4,<10` | Unified exponential backoff across all three API clients | v9.1.4 released 2026-02-07 is current. Tenacity is the only sane cross-SDK retry layer because: (a) the HubSpot SDK's built-in `urllib3.Retry` silently ignores 429 in some configurations (known issue #117); (b) the Anthropic SDK's default 2-retry behaviour must be disabled to prevent doubling; (c) tenacity is the only library that lets you inspect `Retry-After` headers uniformly across SDK exceptions and `requests.HTTPError`. |
| `requests` | `>=2.32.0,<3` | Chorus AI REST calls, Teams/Slack webhook POSTs | Chorus has no Python SDK — plain `requests` is correct. v2.32.0 patched CVE-2024-35195 (certificate verification bypass). Do NOT use the `hubspot-api-client`'s internal `urllib3` for external calls — keep API surface separation clean. |
| `beautifulsoup4` | `>=4.12.0,<5` | Strip HTML from HubSpot email engagement bodies | HubSpot email bodies arrive as raw HTML. bs4 + `html.parser` (stdlib) is the correct minimal-dependency approach. v4.12 is sufficient; latest is 4.14.x. No need to pin tightly — this library has a clean API stability record. |
| `tiktoken` | `>=0.7.0,<1` | Count tokens before Claude API call to guard context window | v0.13.0 released 2026-05-15 is current. Needed to measure assembled prompt + activity history against the claude-sonnet-4-6 200k context window before sending. Do NOT use `len(text) / 4` estimates — tiktoken with `cl100k_base` encoding is the accurate approach for Claude models. |

### requirements.txt Format Recommendation

Use `requirements.txt` (not `pyproject.toml`) for this project.

**Rationale:** The project has no package to distribute — it is a collection of scripts. `pyproject.toml` is for packages. `requirements.txt` pins all transitive dependencies via `pip freeze`, is natively understood by `actions/setup-python`'s `cache: 'pip'` option, and requires zero additional tooling (`uv`, `hatch`, `poetry`). The cache key is `hashFiles('**/requirements.txt')` — exact pinning means reproducible builds.

**Recommended structure:**

```
# Direct dependencies (pin to exact version for CI reproducibility)
hubspot-api-client==12.0.0
anthropic==0.109.1
tenacity==9.1.4
requests==2.32.3
beautifulsoup4==4.14.3
tiktoken==0.13.0

# Transitive dependencies (let pip resolve, or pin via pip freeze)
```

For initial development, use loose bounds (as in PROJECT.md) and run `pip freeze > requirements.txt` once the environment resolves cleanly. Then commit the pinned file.

---

## GitHub Actions Workflow Architecture

### Trigger: workflow_dispatch via Make.com

Make.com triggers the pipeline by POSTing to the GitHub REST API:

```
POST https://api.github.com/repos/{owner}/{repo}/actions/workflows/campaign.yml/dispatches
Authorization: Bearer <GITHUB_PAT>
Content-Type: application/json

{
  "ref": "main",
  "inputs": {
    "contact_id": "123456789",
    "contact_email": "contact@example.com.au"
  }
}
```

**GitHub PAT scope required:** `actions:write` (fine-grained) or `repo` (classic). Store as a Make.com connection credential, not hardcoded in the scenario.

**workflow_dispatch input types:** Both `contact_id` and `contact_email` must be typed as `string` — there is no `number` type that survives JSON serialisation safely across Make.com → GitHub API → workflow env vars.

**Input limit:** As of 2025-12-04, workflow_dispatch supports up to 25 inputs (increased from 10). No constraint for this project.

### Runner and Python Setup

```yaml
runs-on: ubuntu-latest

steps:
  - uses: actions/checkout@v4

  - uses: actions/setup-python@v6
    with:
      python-version: '3.12'
      cache: 'pip'

  - run: pip install -r requirements.txt
    working-directory: Mid Market
```

**Why `cache: 'pip'`:** The pip global cache directory (not the virtualenv) is cached keyed on `hashFiles('**/requirements.txt')`. On cache hit, `pip install` resolves instantly because wheels are already present. On a cold run (first run or requirements change), install takes ~30s.

**Why no virtualenv:** GitHub Actions runners are single-use. A venv adds 5-10s overhead and provides no isolation benefit. Install directly into the runner's system Python.

### Secrets

All secrets are stored as GitHub Actions repository secrets. Reference pattern:

```yaml
env:
  HUBSPOT_API_KEY: ${{ secrets.HUBSPOT_API_KEY }}
  ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
  CHORUS_API_TOKEN: ${{ secrets.CHORUS_API_TOKEN }}
  TEAMS_WEBHOOK_URL: ${{ secrets.TEAMS_WEBHOOK_URL }}
```

**Do NOT pass secrets as `workflow_dispatch` inputs.** Inputs appear in the GitHub Actions UI and run logs. Secrets are redacted from logs when referenced via `secrets.*`.

**GITHUB_PAT for Make.com:** This token belongs in Make.com's credential store, not in the repo's GitHub Actions secrets. It is used by Make.com to trigger the workflow, not by the workflow itself.

### Inter-Step Data: $RUNNER_TEMP

All Python scripts read/write JSON via `$RUNNER_TEMP` environment variable:

```python
import os, json
RUNNER_TEMP = os.environ.get("RUNNER_TEMP", ".")
output_path = os.path.join(RUNNER_TEMP, "hubspot_contact.json")
```

**Why $RUNNER_TEMP over workspace:** `$RUNNER_TEMP` is cleaned up after the job. It is not committed to the repo checkout. It survives across steps within the same job. Avoids the need to `.gitignore` sensitive intermediate files. Avoids environment variable size limits (HubSpot email history blows past 64KB env var limits on large accounts).

**Why not artifacts for inter-step:** `upload-artifact` / `download-artifact` adds latency and is designed for cross-job data, not within-job step communication. Use `$RUNNER_TEMP` within a job; use artifacts for cross-job or post-job retrieval.

### Artifact Upload

```yaml
- uses: actions/upload-artifact@v4
  with:
    name: campaign-output-${{ github.run_id }}
    path: ${{ runner.temp }}/campaign_output.json
    retention-days: 7

- uses: actions/upload-artifact@v4
  if: failure()
  with:
    name: failed-contacts-${{ github.run_id }}
    path: ${{ runner.temp }}/failed_contacts.json
    retention-days: 30
```

**Why unique artifact names with `run_id`:** upload-artifact v4 artifacts are immutable — a second run attempting to upload `campaign-output` would fail without a unique name. Appending `run_id` ensures no collision.

**Why `runner.temp` expression vs `$RUNNER_TEMP`:** In `with:` blocks, use `${{ runner.temp }}` (Actions expression). In `run:` blocks, use `$RUNNER_TEMP` (shell env var). Both resolve to the same path.

---

## API Client Patterns

### HubSpot Client (hubspot-api-client v12)

```python
from hubspot import HubSpot
from hubspot.crm.contacts.exceptions import ApiException

client = HubSpot(access_token=os.environ["HUBSPOT_API_KEY"])
```

**Key API endpoints used:**
- Contacts v3: `client.crm.contacts.basic_api.get_by_id(contact_id, properties=[...])`
- Engagements v1 (note creation): `requests.post("https://api.hubapi.com/engagements/v1/engagements", ...)` — this endpoint is NOT wrapped in the v12 SDK client; use `requests` directly with `Authorization: Bearer` header
- Owners: `client.crm.owners.owners_api.get_by_id(owner_id)`
- Associations (v4): `client.crm.associations.v4.basic_api.get_all(contact_id, "contacts", "meetings")`

**Why requests for engagements v1:** The HubSpot Python SDK v12 provides full v3 API coverage but the legacy engagements v1 endpoint (used for note creation with rich HTML body) is not wrapped. Direct `requests` call is necessary and is the documented pattern in HubSpot's own developer guides.

**Exception to check for retry:** `ApiException` has a `.status` attribute (integer HTTP code). Check `e.status == 429` or `e.status >= 500`.

### Anthropic Client

```python
import anthropic

client = anthropic.Anthropic(
    api_key=os.environ["ANTHROPIC_API_KEY"],
    max_retries=0,  # REQUIRED: disable SDK built-in retries; tenacity handles all retry logic
)
```

**Model:** `claude-sonnet-4-6` with `max_tokens=16384` as specified in PROJECT.md.

**Prompt caching pattern** (cache the static system prompt + prompt template; keep per-contact data after the cache break):

```python
response = client.messages.create(
    model="claude-sonnet-4-6",
    max_tokens=16384,
    system=[
        {
            "type": "text",
            "text": STATIC_SYSTEM_INSTRUCTIONS,  # Australian English rules, output schema, guardrails
            "cache_control": {"type": "ephemeral"},  # 5-min TTL, 1,024-token minimum for Sonnet 4.6
        }
    ],
    messages=[
        {
            "role": "user",
            "content": assembled_prompt,  # contact data + activity history — NOT cached, varies per contact
        }
    ],
)
```

**Cache economics:** The system prompt (~500-800 tokens of guardrail instructions) plus the static prompt template text (~2,000-4,000 tokens) is worth caching if multiple contacts are processed in a 5-minute window. Single-contact runs still benefit from the cache write on the first call. Cache writes cost 1.25x base input price; reads cost 0.1x. On a 3,000-token static block, a cache hit saves ~$0.003 per call — modest but free to implement.

**Critical rule:** Any value that varies per contact or per run (contact name, date, activity history) MUST appear AFTER the last `cache_control` breakpoint in the messages array. A timestamp inside the cached system block invalidates the cache on every call.

**Why `max_retries=0`:** The SDK defaults to `max_retries=2` with its own 1-2s exponential backoff. With tenacity also wrapping the call, you get retry-doubling: a single 429 can trigger up to 2 SDK retries × 6 tenacity attempts = 12 total API calls. Setting `max_retries=0` means tenacity is the sole retry authority.

### Tenacity Retry Pattern (unified across all three clients)

```python
from tenacity import (
    retry,
    stop_after_attempt,
    stop_after_delay,
    wait_random_exponential,
    retry_if_exception,
)


def _is_retryable(exc) -> bool:
    """Return True for 429 and 5xx. False for all other 4xx (permanent failures)."""
    # HubSpot SDK exceptions
    from hubspot.crm.contacts.exceptions import ApiException as HubSpotApiException
    if isinstance(exc, HubSpotApiException):
        return exc.status == 429 or exc.status >= 500

    # requests.HTTPError (Chorus AI, engagements v1, webhooks)
    import requests
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        code = exc.response.status_code
        return code == 429 or code >= 500

    # Anthropic SDK exceptions
    import anthropic
    if isinstance(exc, anthropic.RateLimitError):
        return True
    if isinstance(exc, anthropic.APIStatusError):
        return exc.status_code >= 500

    # Network-level errors (timeout, connection reset) — always retryable
    if isinstance(exc, (requests.ConnectionError, requests.Timeout)):
        return True

    return False


class _RetryAfterWait:
    """Honour Retry-After header if present; otherwise return 0 to defer to wait_random_exponential."""
    def __call__(self, retry_state):
        exc = retry_state.outcome.exception()
        if exc and hasattr(exc, "response") and exc.response is not None:
            val = exc.response.headers.get("Retry-After")
            if val:
                try:
                    return float(val)
                except ValueError:
                    pass
        return 0


RETRY_KWARGS = dict(
    retry=retry_if_exception(_is_retryable),
    wait=wait_random_exponential(multiplier=1, min=1, max=60) | _RetryAfterWait(),
    stop=stop_after_attempt(6) | stop_after_delay(300),
    reraise=True,
)
```

**Why `stop_after_delay(300)` not `stop_after_delay(60)`:** `stop_after_delay(60)` (as in the rebuild-prompt.md reference) is too aggressive for HubSpot 429s during business hours, where `Retry-After` can be 30-60 seconds. 300 seconds (5 minutes) ensures at least one retry cycle completes after a long rate-limit wait. The outer GitHub Actions job timeout (`timeout-minutes: 15` on the job) is the hard wall.

---

## What NOT to Use

| Option | Why Rejected |
|--------|-------------|
| `pyproject.toml` for dependency management | No package to distribute; adds tooling overhead (needs `pip install .` or a build backend); `requirements.txt` + `pip freeze` is simpler and natively cached by `actions/setup-python`. |
| `hubspot-api-client-async` | All scripts are synchronous; async adds complexity for no throughput benefit in a sequential pipeline. |
| `urllib3.Retry` built into HubSpot client | Silently fails to retry 429s in some configurations (known GitHub issue #117). Tenacity is reliable and testable. |
| Anthropic SDK's built-in retries (default `max_retries=2`) | Stacks with tenacity causing up to 12 API calls per intended single retry. Always set `max_retries=0`. |
| `python-dotenv` | Env vars are injected by GitHub Actions secrets. `.env` files have no role in this pipeline and would be a security risk if accidentally committed. |
| Node.js / TypeScript for scripts | Explicitly out of scope per PROJECT.md constraints. Python 3.12 only. |
| `actions/upload-artifact@v1/v2/v3` | Artifact service for legacy versions was sunset 2025-02-01. Use v4 only. |
| `actions/checkout@v2/v3` | v2/v3 use the deprecated `set-output` and Node 16 runtime. Use v4. |
| Docker container jobs | Adds ~60s pull overhead and complexity. Ubuntu runner pre-installs Python 3.12; `setup-python@v6` is sufficient. |
| `tiktoken` with `gpt2` encoding | Use `cl100k_base` encoding for Claude models — it matches the BPE vocabulary Claude's token counter uses. |

---

## Alternatives Considered

| Category | Recommended | Alternative | Why Not |
|----------|-------------|-------------|---------|
| Retry library | `tenacity>=9.1.4` | `backoff`, `stamina`, `retry` | Tenacity is the only one with composable `wait` strategies (supports `|` operator to combine `wait_random_exponential` with `Retry-After` header inspection). `backoff` has no `Retry-After` support. `stamina` is Hynek's opinionated wrapper around tenacity — fine, but adds an unnecessary layer. |
| Dependency format | `requirements.txt` | `pyproject.toml`, `Pipfile`, `uv.lock` | Scripts-only project; pip + freeze is the lowest-friction approach. uv is excellent but adds a non-standard tool to the CI install path. |
| HTML parsing | `beautifulsoup4` + `html.parser` | `lxml`, `html2text` | `html.parser` is stdlib — no extra compile step. `lxml` is faster but HubSpot email parsing does not need C-extension speed. `html2text` is an alternative but bs4 gives more control over stripping vs converting. |
| Token counting | `tiktoken` | Anthropic's native `count_tokens` API call | `tiktoken` is local and instant. The Anthropic `count_tokens` endpoint costs one API call per prompt — wasteful before every `messages.create`. |
| GitHub trigger | `workflow_dispatch` | `repository_dispatch` | `workflow_dispatch` shows in the GitHub UI with named inputs and supports manual re-runs from the UI. `repository_dispatch` is opaque and requires a custom event type. |

---

## Installation

```bash
# In the Mid Market/ project subfolder
pip install \
  "hubspot-api-client>=12.0.0,<13" \
  "anthropic>=0.109.0,<1" \
  "tenacity>=9.1.4,<10" \
  "requests>=2.32.0,<3" \
  "beautifulsoup4>=4.12.0,<5" \
  "tiktoken>=0.7.0,<1"

# Pin transitive dependencies for reproducible CI
pip freeze > requirements.txt
```

---

## Sources

- [hubspot-api-client on PyPI — v12.0.0, released 2025-05-07](https://pypi.org/project/hubspot-api-client/)
- [HubSpot Python SDK GitHub — CHANGELOG.md](https://github.com/HubSpot/hubspot-api-python/blob/master/CHANGELOG.md)
- [HubSpot Python SDK GitHub — README.md](https://github.com/HubSpot/hubspot-api-python/blob/master/README.md)
- [HubSpot SDK retry issue #117 — urllib3 Retry silently fails on 429](https://github.com/HubSpot/hubspot-api-python/issues/117)
- [anthropic on PyPI — v0.109.1, released 2026-06-09](https://pypi.org/project/anthropic/)
- [Anthropic prompt caching — official docs](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
- [tenacity on PyPI — v9.1.4, released 2026-02-07](https://pypi.org/project/tenacity/)
- [tenacity GitHub](https://github.com/jd/tenacity)
- [tiktoken on PyPI — v0.13.0, released 2026-05-15](https://pypi.org/project/tiktoken/)
- [beautifulsoup4 on PyPI — v4.14.x](https://pypi.org/project/beautifulsoup4/)
- [actions/setup-python — v6, released 2026-01-22](https://github.com/actions/setup-python)
- [actions/upload-artifact v4 announcement](https://github.blog/news-insights/product-news/get-started-with-v4-of-github-actions-artifacts/)
- [GitHub Actions artifact service v1/v2/v3 deprecation notice](https://github.blog/changelog/2024-12-05-deprecation-notice-github-pages-actions-to-require-artifacts-actions-v4-on-github-com/)
- [GitHub Actions workflow_dispatch — 25 inputs support (2025-12-04)](https://github.blog/changelog/2025-12-04-actions-workflow-dispatch-workflows-now-support-25-inputs/)
- [GitHub Actions REST API — workflow dispatch endpoint](https://docs.github.com/en/rest/actions/workflows)
- [Anthropic SDK max_retries=0 — DeepWiki request lifecycle](https://deepwiki.com/anthropics/anthropic-sdk-python/4.5-request-lifecycle-and-error-handling)
