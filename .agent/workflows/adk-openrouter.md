---
description: How to use Google ADK with OpenRouter in this project
---

# Google ADK + OpenRouter Setup

This project uses **uv** for package management, **Google ADK** for agent development, and **OpenRouter** as the LLM provider.

## Project Configuration

- **Package Manager**: uv (not pip)
- **Python**: 3.13.2
- **Key Dependencies**: google-adk, litellm, python-dotenv

## Key Files

- `agent.py` - Main agent module with OpenRouter/LiteLLM integration
- `.env` - Contains `OPENROUTER_API_KEY` (not committed)
- `.env.example` - Template for environment variables

## How ADK Works with OpenRouter

### Import Structure
```python
from google.adk.agents import LlmAgent
from google.adk.models import LiteLlm  # NOT google.adk.llm
```

### Creating an Agent with OpenRouter
```python
from google.adk.agents import LlmAgent
from google.adk.models import LiteLlm

# LiteLlm bridges ADK to OpenRouter
llm = LiteLlm(model="openrouter/anthropic/claude-sonnet-4")

agent = LlmAgent(
    name="my_agent",
    model=llm,
    description="Agent description",
    instruction="System prompt here",
)
```

### OpenRouter Model Format
Models use the format: `openrouter/provider/model-name`

Examples:
- `openrouter/anthropic/claude-sonnet-4`
- `openrouter/openai/gpt-4o`
- `openrouter/google/gemini-2.0-flash`
- `openrouter/mistralai/mistral-large`

## ADK Module Structure

Key modules in `google.adk`:
- `agents` - LlmAgent, Agent base classes
- `models` - LiteLlm, model wrappers
- `tools` - Tool definitions
- `runners` - Agent execution
- `sessions` - Session management
- `memory` - Memory/state management

## Running Commands

// turbo-all
```bash
# Run any Python file
uv run python <file.py>

# Add new dependencies
uv add <package-name>

# Test agent imports
uv run python -c "from agent import create_agent; print('OK')"
```

## Environment Variables

Required in `.env`:
```
OPENROUTER_API_KEY=sk-or-v1-...
```

## Quick Reference

| What | Where |
|------|-------|
| Agent creation | `agent.py` |
| LiteLlm import | `from google.adk.models import LiteLlm` |
| LlmAgent import | `from google.adk.agents import LlmAgent` |
| OpenRouter docs | https://openrouter.ai/docs |
| ADK GitHub | https://github.com/google/adk-python |
