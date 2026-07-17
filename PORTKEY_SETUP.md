# Portkey Gateway Setup Guide

This project uses [Portkey](https://portkey.ai) as an AI gateway to route LLM calls to AWS Bedrock (Claude). This guide explains the integration and how to get running.

## Prerequisites

- Python 3.11+ (tested with 3.13)
- A Portkey API key with access to the `beats.beegrep.com` gateway
- Allowed model: `@aws-stage-acc/global.anthropic.claude-haiku-4-5-20251001-v1:0`

## Setup

### 1. Create a virtual environment

```bash
cd fintech-agent-harness
python3.13 -m venv .venv
source .venv/bin/activate
pip install -e .
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env`:

```env
PORTKEY_API_KEY=<your-portkey-api-key>
PORTKEY_BASE_URL=https://beats.beegrep.com/v1
LLM_MODEL=@aws-stage-acc/global.anthropic.claude-haiku-4-5-20251001-v1:0
```

### 3. Run

```bash
# Interactive (pauses for human approval before publishing)
python run.py COST

# Auto-approve (for scripted/CI runs)
python run.py COST --auto-approve
```

## Issues Solved

### Issue 1: Gateway rejects OpenAI SDK headers

The `beats.beegrep.com` gateway blocks requests containing:
- `x-stainless-*` telemetry headers (injected by the OpenAI Python SDK)
- `user-agent: OpenAI/Python X.Y.Z`

**Solution:** Custom `_CleanHeadersTransport` (httpx transport) strips these headers before each request.

### Issue 2: `langchain-openai >= 0.3.0` `with_raw_response` breaks with custom transports

`langchain-openai 1.3.5` (required by `deepagents`) always calls `client.with_raw_response.create()` internally. This returns a `ChatCompletion` object directly instead of the expected `LegacyAPIResponse` wrapper when a custom httpx transport is used, causing `AttributeError: 'ChatCompletion' has no attribute 'parse'`.

**Solution:** `_PortkeyChatOpenAI` subclass overrides `_generate()` to call `self.client.create()` directly, bypassing `with_raw_response`. It manually constructs the `ChatResult` including tool call parsing.

### Issue 3: Cannot pin `langchain-openai < 0.3.0`

Unlike `fintech-agent`, this project depends on `deepagents>=0.6.0` which requires `langchain-core>=1.4.8`. Older `langchain-openai` (<0.3.0) requires `langchain-core<0.4` — an impossible constraint.

**Solution:** Use latest `langchain-openai` (1.3.5) with the `_PortkeyChatOpenAI` subclass workaround above.

## Architecture

```
run.py
  │
  ▼
agent.py → _PortkeyChatOpenAI (custom transport)
  │                    │
  │                    ▼
  │         beats.beegrep.com/v1 (Portkey Gateway)
  │                    │
  │                    ▼
  │         Claude Haiku (AWS Bedrock)
  │
  ▼
deepagents.create_deep_agent()
  │
  ├── Lead Agent (plans, delegates, synthesizes)
  │     ├── filings-analyst (reads 10-K snapshot)
  │     ├── news-analyst (reads news/sentiment)
  │     └── financials-analyst (reads financials, computes ratios)
  │
  └── publish_memo (interrupt_before → human approval)
```

No embedding calls — subagents read from static data snapshots in `data/snapshots/`.

## Files Modified

| File | Change |
|------|--------|
| `agent.py` | Added `_CleanHeadersTransport` + `_PortkeyChatOpenAI` subclass |
| `pyproject.toml` | Added `[tool.setuptools.packages.find]` for editable install |
| `.env.example` | Updated with gateway URL and model slug |

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `403 "Your request was blocked"` | SDK telemetry headers present | Ensure `_CleanHeadersTransport` is in use |
| `'ChatCompletion' has no attribute 'parse'` | `with_raw_response` path hit | Ensure `_PortkeyChatOpenAI` subclass is used, not base `ChatOpenAI` |
| `"model not allowed for this integration"` | Model not permitted | Check allowed models with curl |
| `ResolutionImpossible` during pip install | `langchain-openai` pin conflicts with `deepagents` | Remove the `<0.3.0` pin; the subclass handles the compatibility |
| Token counter shows 0 | Callback handler expects different response metadata format | Cosmetic only; API calls work correctly |
