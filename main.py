#!/usr/bin/env python3
"""
Google Auto Index — Check & Submit URLs from a sitemap to Google Indexing API.

Usage:
    python main.py check          # Check index status of all sitemap URLs
    python main.py submit         # Submit indexing request for URLs NOT indexed
    python main.py submit-all     # Submit indexing request for ALL sitemap URLs
    python main.py check --submit # Check then auto-submit unindexed URLs
"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from src.google_services import GoogleIndexingClient
from src.reporter import write_report
from src.sitemap_parser import fetch_urls

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

DEFAULT_CONFIG = "config.json"


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    # Strip underscore-prefixed keys (comments)
    return {k: v for k, v in cfg.items() if not k.startswith("_")}


def resolve_key_path(key_path: str, config_dir: str) -> str:
    """If the key path is relative, resolve it relative to the config file's directory."""
    p = Path(key_path)
    if p.is_absolute():
        return str(p)
    return str(Path(config_dir) / p)


def main():
    parser = argparse.ArgumentParser(
        description="Check and submit URLs from a sitemap to Google Indexing."
    )
    parser.add_argument(
        "action",
        nargs="?",
        choices=["check", "submit", "submit-all", "check-submit"],
        default="check",
        help=(
            "check       — check index status only\n"
            "submit      — submit only NOT indexed URLs\n"
            "submit-all  — submit ALL sitemap URLs\n"
            "check-submit — check first, then auto-submit unindexed URLs"
        ),
    )
    parser.add_argument(
        "--config",
        default=DEFAULT_CONFIG,
        help=f"Path to config JSON (default: {DEFAULT_CONFIG})",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=None,
        help="Override delay in seconds between API requests",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse sitemap and show URLs but do not call any API",
    )
    parser.add_argument(
        "--urls-only",
        action="store_true",
        help="Only print the extracted URLs from the sitemap, then exit",
    )

    args = parser.parse_args()
    config_path = args.config

    if not os.path.exists(config_path):
        print(
            f"❌ Config file not found: {config_path}\n"
            f"   Copy config.template.json to {config_path} and fill in your credentials."
        )
        sys.exit(1)

    config = load_config(config_path)
    config_dir = os.path.dirname(os.path.abspath(config_path))
    key_path = resolve_key_path(config["service_account_key_path"], config_dir)

    sitemap_url = config["sitemap_url"]
    site_url = config.get("site_url", "sc-domain:anantafatur.dev")
    output_dir = config.get("output_dir", "reports")
    delay = (
        args.delay
        if args.delay is not None
        else config.get("request_delay_seconds", 1.0)
    )

    # ── Step 1: Parse sitemap ──────────────────────────────────────
    print(f"🌐 Fetching sitemap: {sitemap_url}")
    try:
        urls = fetch_urls(sitemap_url)
    except Exception as e:
        print(f"❌ Failed to parse sitemap: {e}")
        sys.exit(1)

    print(f"✅ Found {len(urls)} URLs in sitemap\n")

    if args.urls_only:
        for u in urls:
            print(u)
        return

    if args.dry_run:
        print("🔍 DRY RUN — no API calls will be made\n")
        print("URLs that would be processed:")
        for u in urls:
            print(f"  • {u}")
        return

    # ── Step 2: Service account check ──────────────────────────────
    if not os.path.exists(key_path):
        print(f"❌ Service account key not found: {key_path}")
        sys.exit(1)

    client = GoogleIndexingClient(key_path, site_url)

    # ── Step 3: Execute action ─────────────────────────────────────
    def _is_not_indexed(state: str) -> bool:
        s = state.lower()
        return "not indexed" in s

    if args.action == "check-submit":
        # Check first, then submit unindexed
        check_results = client.check_bulk(urls, delay=delay)
        not_indexed = [
            r.url for r in check_results if _is_not_indexed(r.coverage_state)
        ]
        submit_results = None
        if not_indexed:
            print(f"\n🚀 Submitting {len(not_indexed)} unindexed URLs...")
            submit_results = client.submit_bulk(not_indexed, delay=delay)
        else:
            print("\n✅ All URLs are already indexed! Nothing to submit.")
        write_report(output_dir, "check-submit", check_results, submit_results)

    elif args.action == "check":
        check_results = client.check_bulk(urls, delay=delay)
        write_report(output_dir, "check", check_results)

    elif args.action == "submit":
        # First check, then submit only unindexed
        check_results = client.check_bulk(urls, delay=delay)
        not_indexed = [
            r.url for r in check_results if _is_not_indexed(r.coverage_state)
        ]
        if not_indexed:
            print(f"\n🚀 Submitting {len(not_indexed)} unindexed URLs...")
            submit_results = client.submit_bulk(not_indexed, delay=delay)
        else:
            submit_results = None
            print("\n✅ All URLs are already indexed! Nothing to submit.")
        write_report(output_dir, "submit", check_results, submit_results)

    elif args.action == "submit-all":
        check_results = client.check_bulk(urls, delay=delay)
        print(f"\n🚀 Submitting ALL {len(urls)} URLs...")
        submit_results = client.submit_bulk(urls, delay=delay)
        write_report(output_dir, "submit-all", check_results, submit_results)

    print("\n🎉 Done!")


if __name__ == "__main__":
    main()
