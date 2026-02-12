#!/usr/bin/env python3
"""Minimal OpenAI SDK example against this gateway/tunnel."""

from __future__ import annotations

import argparse
import os
import sys


def normalize_base_url(url: str) -> str:
    base = url.rstrip("/")
    if base.endswith("/v1"):
        return base
    return f"{base}/v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Call the local LLM gateway with OpenAI SDK.")
    parser.add_argument(
        "--base-url",
        default=os.getenv("BASE_URL", ""),
        help="Gateway base URL, with or without /v1 (or env BASE_URL).",
    )
    parser.add_argument(
        "--api-key",
        default=os.getenv("API_KEY", ""),
        help="Gateway API key (or env API_KEY).",
    )
    parser.add_argument(
        "--model",
        default=os.getenv("MODEL", "llama3.2:3b"),
        help="Model name (default: llama3.2:3b or env MODEL).",
    )
    parser.add_argument(
        "--prompt",
        default=os.getenv("PROMPT", "Say hello in one short sentence."),
        help="Prompt text (or env PROMPT).",
    )
    parser.add_argument(
        "--stream",
        action="store_true",
        help="Use streaming output.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.base_url:
        print("Missing base URL. Set --base-url or BASE_URL.", file=sys.stderr)
        return 1
    if not args.api_key:
        print("Missing API key. Set --api-key or API_KEY.", file=sys.stderr)
        return 1

    try:
        from openai import OpenAI
    except ImportError:
        print("Missing dependency: openai. Install with `uv add openai`.", file=sys.stderr)
        return 1

    client = OpenAI(
        base_url=normalize_base_url(args.base_url),
        api_key=args.api_key,
    )

    if args.stream:
        stream = client.chat.completions.create(
            model=args.model,
            messages=[{"role": "user", "content": args.prompt}],
            stream=True,
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content if chunk.choices else None
            if delta:
                print(delta, end="", flush=True)
        print()
        return 0

    response = client.chat.completions.create(
        model=args.model,
        messages=[{"role": "user", "content": args.prompt}],
    )
    print(response.choices[0].message.content)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
