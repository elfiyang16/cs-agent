# Conventions

- Keep user-facing text, prompts, eval cases, code comments, and docs in English.
- Keep seed data synthetic and obviously fake.
- Never commit `.env`, API keys, JWT secrets, customer data, or private support content.
- Prefer small changes with eval evidence.
- Run `pytest`, `ruff check .`, and the relevant eval script before merging meaningful agent changes.
