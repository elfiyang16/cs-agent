---
paths:
  - "**/*.py"
---

# Python Code Style

## Type Hints
Use explicit type hints for function arguments and return values.
Prefer concrete collection types such as `dict[str, Any]` and `list[ChatLog]`
over untyped `dict` or `list`.

## Async Code
Keep database, Redis, WebSocket, and agent calls async when they touch I/O.
Avoid blocking calls inside request handlers and WebSocket loops.

## Docstrings
Add docstrings for modules, public classes, and helpers where the intent is not
obvious from the name. Keep them short and practical.

```python
def process_message(message: str, user_id: str) -> dict[str, Any]:
    """Process one customer message for a user session.

    Args:
        message: Customer-visible input text.
        user_id: Authenticated user identifier.

    Returns:
        Response payload for the chat client.
    """
```

## Error Handling
Log failures with structured event names and relevant identifiers.
Return customer-safe messages from API and agent boundaries.
Do not leak stack traces, prompts, tokens, or infrastructure details.

## Naming
Use descriptive English names for functions, variables, tests, and log events.
Use a leading underscore for private helpers, for example `_budget_key`.
