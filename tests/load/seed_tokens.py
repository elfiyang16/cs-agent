"""Issue JWT tokens for k6 load tests."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_BASE_DIR))

from app.api.auth import issue_token  # noqa: E402


def main() -> None:
    """Create user/token pairs and write them to tokens.json."""
    parser = argparse.ArgumentParser(description="Issue JWT tokens for load testing")
    parser.add_argument("--count", type=int, default=100, help="Number of tokens to issue")
    parser.add_argument("--prefix", default="loadtest", help="user_id prefix")
    parser.add_argument(
        "--output",
        default=str(Path(__file__).resolve().parent / "tokens.json"),
        help="Output path",
    )
    args = parser.parse_args()

    tokens = []
    for i in range(args.count):
        user_id = f"{args.prefix}-{i:04d}"
        access_token, _ = issue_token(user_id)
        tokens.append({"user_id": user_id, "token": access_token})

    output_path = Path(args.output)
    output_path.write_text(json.dumps(tokens, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Issued {len(tokens)} tokens -> {output_path}")


if __name__ == "__main__":
    main()
