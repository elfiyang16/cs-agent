---
paths:
  - "tests/**"
---

# Testing Guidelines

## Scope
Tests should cover customer-visible behavior, tool decisions, persistence
boundaries, token budget logic, auth, and WebSocket message handling.

## Async Tests
Use `pytest.mark.asyncio` for async functions and mock external I/O with
`AsyncMock`.

## Fixtures
Keep fixtures small and focused. Patch startup dependencies such as Redis,
PostgreSQL, and RAG initialization when endpoint tests do not need real services.

## Example
```python
import pytest

@pytest.mark.asyncio
async def test_async_function():
    result = await some_async_function()
    assert result is not None
```

## Useful Commands
```bash
# Run the full test suite.
pytest

# Run one test file.
pytest tests/test_specific.py

# Run one test function.
pytest tests/test_specific.py::test_function_name

# Run with verbose output.
pytest -v
```

## Eval Coverage
When changing prompts, tools, or policies, update golden eval cases if behavior
changes intentionally. Prefer adding regression cases for observed failures over
only changing thresholds.
