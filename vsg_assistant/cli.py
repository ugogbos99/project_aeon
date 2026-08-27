"""Command-line interface for the VSG assistant.

Usage:
    python -m vsg_assistant.cli crawl [--max-pages N] [--refresh]
    python -m vsg_assistant.cli index
    python -m vsg_assistant.cli ask "your question"
    python -m vsg_assistant.cli chat
"""
from __future__ import annotations

import argparse
import sys

from vsg_assistant.crawler import crawl
from vsg_assistant.indexer import build_index
from vsg_assistant.qa import ask


def main() -> None:
    parser = argparse.ArgumentParser(description="HPE Aruba VSG documentation assistant")
    sub = parser.add_subparsers(dest="command", required=True)

    p_crawl = sub.add_parser("crawl", help="Download all VSG pages")
    p_crawl.add_argument("--max-pages", type=int, default=2000)
    p_crawl.add_argument("--refresh", action="store_true", help="Re-download pages already cached")

    sub.add_parser("index", help="Build the search index from downloaded pages")

    p_ask = sub.add_parser("ask", help="Ask a single question")
    p_ask.add_argument("question", type=str)

    sub.add_parser("chat", help="Interactive question loop")

    args = parser.parse_args()

    if args.command == "crawl":
        try:
            crawl(max_pages=args.max_pages, refresh=args.refresh)
        except RuntimeError as exc:
            sys.exit(f"Error: {exc}")
    elif args.command == "index":
        build_index()
    elif args.command == "ask":
        try:
            print(ask(args.question))
        except RuntimeError as exc:
            sys.exit(f"Error: {exc}")
    elif args.command == "chat":
        print("VSG assistant ready. Type a question (or 'exit').")
        while True:
            try:
                query = input("\n> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not query or query.lower() in {"exit", "quit"}:
                break
            try:
                print(ask(query))
            except RuntimeError as exc:
                print(f"Error: {exc}")


if __name__ == "__main__":
    main()
