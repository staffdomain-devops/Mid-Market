---
plan: "01-P02"
phase: 1
title: "scripts/utils.py — DLQ Writer + Retry Infrastructure"
wave: 1
depends_on: []
autonomous: true
files_modified:
  - Mid-Market/scripts/utils.py
requirements: ["ERR-01", "ERR-02", "ERR-03"]

must_haves:
  truths:
    - "write_dlq() writes a JSON sentinel file to RUNNER_TEMP/failed_contacts.json before any main logic"
    - "_is_retryable() correctly handles ApiException (.status), HTTPError (.response.status_code), and Anthropic errors (.status_code)"
    - "RetryAfterWait divides HubSpot Retry-After millisecond values by 1000 (value > 60 triggers division)"
    - "RETRY_KWARGS uses stop_after_attempt(6) | stop_after_delay(300) and reraise=True"
    - "safe_truncate() warns and truncates at 65,000 chars"
  artifacts:
    - path: "Mid-Market/scripts/utils.py"
      provides: "Shared retry and DLQ utilities for all 5 pipeline scripts"
      exports: ["write_dlq", "_is_retryable", "RetryAfterWait", "RETRY_KWARGS", "safe_truncate"]
  key_links:
    - from: "Mid-Market/scripts/utils.py"
      to: "All 5 pipeline scripts"
      via: "from scripts.utils import write_dlq, RETRY_KWARGS, safe_truncate"
      pattern: "from scripts.utils import"
---

<objective>
Create Mid-Market/scripts/utils.py containing all shared utilities used by the five pipeline scripts: the DLQ writer, the retryable exception predicate, the custom RetryAfterWait class (with milliseconds conversion), the RETRY_KWARGS constant, and the safe_truncate helper.

Purpose: Centralise all retry and error-handling logic so each script inherits correct behaviour without reimplementing it. This is the most critical utility file — three of the six non-negotiable CLAUDE.md patterns live here.

Output: Mid-Market/scripts/utils.py exporting write_dlq, _is_retryable, RetryAfterWait, RETRY_KWARGS, safe_truncate.
</objective>

<execution_context>
@$HOME/.claude/get-shit-done/workflows/execute-plan.md
@$HOME/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@Mid-Market/.planning/phases/01-core-pipeline-build/01-RESEARCH.md
@Mid-Market/CLAUDE.md
</context>

<interfaces>
Utils exports consumed by all downstream scripts:

```python
# write_dlq signature
def write_dlq(contact_id: str, contact_email: str, failed_step: str,
              error_message: str, retry_count: int) -> None:
    """Write DLQ sentinel record to RUNNER_TEMP/failed_contacts.json."""

# _is_retryable signature
def _is_retryable(exc: Exception) -> bool:
    """Return True if exc is a 429 or 5xx — retryable. False for all other exceptions."""

# RetryAfterWait class
class RetryAfterWait:
    """Tenacity custom wait strategy that honours Retry-After header (HubSpot uses ms)."""
    def __call__(self, retry_state) -> float: ...

# RETRY_KWARGS dict (spread into @retry decorator)
RETRY_KWARGS: dict  # retry, wait, stop, reraise

# safe_truncate signature
def safe_truncate(value: str, prop_name: str, limit: int = 65_000) -> str:
    """Truncate value to limit chars with warning; returns value unchanged if within limit."""
```
</interfaces>

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: Implement utils.py with all shared utilities</name>
  <files>Mid-Market/scripts/utils.py</files>
  <read_first>
    - Mid-Market/.planning/phases/01-core-pipeline-build/01-RESEARCH.md (Pattern 3: Tenacity Retry, Pattern 4: DLQ Sentinel, Pattern 6: _is_retryable Predicate, Pattern 7: safe_truncate)
    - Mid-Market/CLAUDE.md (Critical Implementation Rules — rule 3: HubSpot Retry-After is in MILLISECONDS)
  </read_first>
  <behavior>
    - Test 1: write_dlq writes valid JSON to $RUNNER_TEMP/failed_contacts.json containing all 6 fields (contact_id, contact_email, failed_step, error_message, timestamp, retry_count)
    - Test 2: write_dlq with retry_count=0 and error_message="script_started" writes sentinel correctly (sentinel pattern)
    - Test 3: _is_retryable returns True for ApiException with status=429
    - Test 4: _is_retryable returns True for ApiException with status=500
    - Test 5: _is_retryable returns False for ApiException with status=400
    - Test 6: _is_retryable returns True for requests.HTTPError with response.status_code=429
    - Test 7: _is_retryable returns False for requests.HTTPError with response.status_code=404
    - Test 8: _is_retryable returns True for requests.Timeout
    - Test 9: RetryAfterWait returns value/1000 when Retry-After header is "10000" (ms -> s conversion)
    - Test 10: RetryAfterWait returns raw value when Retry-After header is "30" (under 60, treat as seconds)
    - Test 11: safe_truncate returns value unchanged when len <= 65000
    - Test 12: safe_truncate truncates and appends "..." when len > 65000
  </behavior>
  <action>
    Create Mid-Market/scripts/__init__.py (empty file) if it does not exist — required for "from scripts.utils import" to work.

    Create Mid-Market/scripts/utils.py implementing:

    IMPORTS:
    - json, os, sys
    - from datetime import datetime, timezone
    - from tenacity import retry, stop_after_attempt, stop_after_delay, wait_random_exponential, retry_if_exception
    - from hubspot.exceptions import ApiException
    - from requests.exceptions import HTTPError, ConnectionError as ReqConnectionError, Timeout

    CONSTANTS:
    - RUNNER_TEMP = os.environ.get("RUNNER_TEMP", "/tmp")
    - DLQ_PATH = os.path.join(RUNNER_TEMP, "failed_contacts.json")
    - HUBSPOT_TEXT_LIMIT = 65_000

    FUNCTION write_dlq(contact_id, contact_email, failed_step, error_message, retry_count):
    - Builds dict with keys: contact_id, contact_email, failed_step, error_message (truncated at 2000 chars), timestamp (datetime.now(timezone.utc).isoformat()), retry_count
    - Writes to DLQ_PATH (os.path.join(RUNNER_TEMP, "failed_contacts.json"))
    - Uses "w" mode to overwrite each time
    - Does NOT raise on failure (write_dlq must never crash a script)

    FUNCTION _is_retryable(exc: Exception) -> bool (per RESEARCH.md Pattern 6):
    - isinstance(exc, ApiException) -> return exc.status == 429 or exc.status >= 500
    - isinstance(exc, HTTPError) -> if exc.response is None: return True; code = exc.response.status_code; return code == 429 or code >= 500
    - isinstance(exc, (ReqConnectionError, Timeout)) -> return True
    - try: import anthropic; isinstance(exc, anthropic.RateLimitError) -> return True; isinstance(exc, anthropic.APIStatusError) -> return exc.status_code >= 500; except ImportError: pass
    - Default: return False

    CLASS RetryAfterWait (per RESEARCH.md Pattern 3 — CRITICAL: ms conversion):
    - __call__(self, retry_state) -> float
    - Get exc from retry_state.outcome.exception()
    - If exc and hasattr(exc, "response") and exc.response is not None:
        val = exc.response.headers.get("Retry-After")
        if val:
            secs = float(val)
            if secs > 60:  # HubSpot returns ms (e.g. 10000 = 10s) — CLAUDE.md rule 3
                secs = secs / 1000
            return min(secs, 30)  # cap at 30s absolute ceiling
    - return 0

    CONSTANT RETRY_KWARGS (dict to spread into @retry):
    retry=retry_if_exception(_is_retryable),
    wait=wait_random_exponential(multiplier=1, min=1, max=60) | RetryAfterWait(),
    stop=stop_after_attempt(6) | stop_after_delay(300),  # 300s per RESEARCH.md (not 60s from rebuild-prompt.md)
    reraise=True

    FUNCTION safe_truncate(value: str, prop_name: str, limit: int = HUBSPOT_TEXT_LIMIT) -> str:
    - If len(value) > limit: print warning to stderr, return value[:limit-3] + "..."
    - Else: return value

    CRITICAL: stop_after_delay(300) NOT stop_after_delay(60) — rebuild-prompt.md has 60 which is too aggressive; HubSpot Retry-After can be 30-60s; 300s gives at least one full retry cycle.
  </action>
  <verify>
    <automated>cd /mnt/c/Users/irahfo/Outreach/Mid\ Market/Mid-Market && python3 -c "from scripts.utils import write_dlq, _is_retryable, RetryAfterWait, RETRY_KWARGS, safe_truncate; print('IMPORTS OK')"</automated>
  </verify>
  <acceptance_criteria>
    - python3 -c "from scripts.utils import write_dlq, _is_retryable, RetryAfterWait, RETRY_KWARGS, safe_truncate; print('OK')" exits 0
    - grep "secs / 1000" Mid-Market/scripts/utils.py returns a match (ms-to-s conversion present)
    - grep "stop_after_delay(300)" Mid-Market/scripts/utils.py returns a match (NOT 60)
    - grep "stop_after_delay(60)" Mid-Market/scripts/utils.py returns NO match
    - grep "reraise=True" Mid-Market/scripts/utils.py returns a match
    - grep "stop_after_attempt(6)" Mid-Market/scripts/utils.py returns a match
    - grep "RUNNER_TEMP" Mid-Market/scripts/utils.py returns a match
    - grep "write_dlq" Mid-Market/scripts/utils.py returns multiple matches (definition + usage)
    - grep "ApiException" Mid-Market/scripts/utils.py returns a match
    - grep "status_code" Mid-Market/scripts/utils.py returns a match (Anthropic error path)
    - grep "65_000" Mid-Market/scripts/utils.py returns a match (safe_truncate limit)
  </acceptance_criteria>
  <done>utils.py exports write_dlq, _is_retryable, RetryAfterWait, RETRY_KWARGS, safe_truncate. All patterns from RESEARCH.md implemented. HubSpot Retry-After ms/1000 conversion present. stop_after_delay(300) used.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| utils.py -> filesystem (RUNNER_TEMP) | DLQ writer writes contact_email and error messages to disk; path must come from env var not user input |
| Exception objects -> log output | Error messages from API exceptions may contain PII or internal system details |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-P02-01 | Information Disclosure | write_dlq error_message field | mitigate | Truncate error_message at 2000 chars; prevents full stack trace with secrets from being written to artifact |
| T-P02-02 | Tampering | DLQ_PATH construction | mitigate | Path built from RUNNER_TEMP env var (GitHub-controlled) + hardcoded filename; no user input in path construction |
| T-P02-03 | Denial of Service | Retry storm without RetryAfterWait | mitigate | RetryAfterWait honours server's rate limit guidance; 30s cap prevents excessively long waits; stop_after_delay(300) provides absolute ceiling |
| T-P02-04 | Elevation of Privilege | _is_retryable accepting non-retryable codes | mitigate | Explicit whitelist (429, 5xx only); 4xx permanent failures fail fast without retry amplification |
</threat_model>

<verification>
After task completes:
1. python3 -c "from scripts.utils import write_dlq, _is_retryable, RetryAfterWait, RETRY_KWARGS, safe_truncate; print('OK')" — exits 0
2. grep "secs / 1000" Mid-Market/scripts/utils.py — returns a match
3. grep "stop_after_delay(300)" Mid-Market/scripts/utils.py — returns a match
4. grep "stop_after_attempt(6)" Mid-Market/scripts/utils.py — returns a match
5. grep "reraise=True" Mid-Market/scripts/utils.py — returns a match
</verification>

<success_criteria>
- utils.py exists in Mid-Market/scripts/ and imports cleanly
- RetryAfterWait divides by 1000 when value > 60 (verified by grep)
- stop_after_delay(300) present (not 60)
- write_dlq writes JSON to RUNNER_TEMP/failed_contacts.json with all 6 required fields
- All 5 exports importable: write_dlq, _is_retryable, RetryAfterWait, RETRY_KWARGS, safe_truncate
</success_criteria>

<output>
After completion, create `.planning/phases/01-core-pipeline-build/01-P02-SUMMARY.md`
</output>
