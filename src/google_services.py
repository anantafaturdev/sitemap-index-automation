"""Google Search Console + Indexing API wrappers."""

import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional

from google.auth import load_credentials_from_file
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

logger = logging.getLogger(__name__)

# API scopes
SCOPES = [
    "https://www.googleapis.com/auth/webmasters.readonly",
    "https://www.googleapis.com/auth/indexing",
]

# Endpoints
SEARCH_CONSOLE_INSPECT = (
    "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect"
)
INDEXING_API = "https://indexing.googleapis.com/v3/urlNotifications:publish"


@dataclass
class IndexStatus:
    url: str
    coverage_state: str
    crawled_self: Optional[str] = None
    verdict: Optional[str] = None
    indexing_allowed: Optional[str] = None
    page_fetch_state: Optional[str] = None
    robots_txt_state: Optional[str] = None
    error: Optional[str] = None
    checked_at: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")


@dataclass
class SubmitResult:
    url: str
    success: bool
    message: str
    submitted_at: str = field(
        default_factory=lambda: datetime.utcnow().isoformat() + "Z"
    )


class GoogleIndexingClient:
    """Client for Google Search Console inspection and Indexing API submission."""

    def __init__(self, service_account_key_path: str, site_url: str):
        self.site_url = site_url
        self.credentials = service_account.Credentials.from_service_account_file(
            service_account_key_path, scopes=SCOPES
        )
        self.session = AuthorizedSession(self.credentials)

    # ------------------------------------------------------------------
    #  Check index status (Search Console URL Inspection API)
    # ------------------------------------------------------------------

    def check_index_status(self, url: str) -> IndexStatus:
        """Inspect a single URL via the Search Console URL Inspection API."""
        payload = {"inspectionUrl": url, "siteUrl": self.site_url}
        try:
            resp = self.session.post(SEARCH_CONSOLE_INSPECT, json=payload, timeout=30)
            data = resp.json()

            if resp.status_code != 200:
                error_msg = data.get("error", {}).get("message", resp.text)
                logger.warning("Inspect failed for %s: %s", url, error_msg)
                return IndexStatus(url=url, coverage_state="ERROR", error=error_msg)

            result = data.get("inspectionResult", {})
            index_status = result.get("indexStatusResult", {})
            verdict = index_status.get("verdict")
            coverage_state = index_status.get("coverageState", "UNKNOWN")
            crawled_self = index_status.get("crawledTime")
            indexing_allowed = index_status.get("indexingAllowed")
            page_fetch_state = result.get("pageFetchState")
            robots_txt_state = result.get("robotsTxtState")

            return IndexStatus(
                url=url,
                coverage_state=coverage_state,
                crawled_self=crawled_self,
                verdict=verdict,
                indexing_allowed=indexing_allowed,
                page_fetch_state=page_fetch_state,
                robots_txt_state=robots_txt_state,
            )

        except Exception as e:
            logger.error("Exception inspecting %s: %s", url, e)
            return IndexStatus(url=url, coverage_state="ERROR", error=str(e))

    # ------------------------------------------------------------------
    #  Submit indexing request (Indexing API)
    # ------------------------------------------------------------------

    def submit_for_indexing(self, url: str) -> SubmitResult:
        """Submit a URL_UPDATED notification via the Indexing API."""
        payload = {"url": url, "type": "URL_UPDATED"}
        try:
            resp = self.session.post(INDEXING_API, json=payload, timeout=30)
            data = resp.json()

            if resp.status_code == 200:
                logger.info("Submitted %s successfully", url)
                return SubmitResult(
                    url=url, success=True, message="URL_UPDATED notification sent"
                )
            else:
                error_msg = data.get("error", {}).get("message", resp.text)
                logger.warning("Submit failed for %s: %s", url, error_msg)
                return SubmitResult(url=url, success=False, message=error_msg)

        except Exception as e:
            logger.error("Exception submitting %s: %s", url, e)
            return SubmitResult(url=url, success=False, message=str(e))

    # ------------------------------------------------------------------
    #  Batch operations
    # ------------------------------------------------------------------

    def check_bulk(self, urls: List[str], delay: float = 1.0) -> List[IndexStatus]:
        """Check index status for a list of URLs with a delay between requests."""
        results: List[IndexStatus] = []
        total = len(urls)
        for i, url in enumerate(urls, 1):
            logger.info("[%d/%d] Inspecting %s", i, total, url)
            status = self.check_index_status(url)
            results.append(status)
            logger.info("       ↳ %s", status.coverage_state)
            if i < total:
                time.sleep(delay)
        return results

    def submit_bulk(self, urls: List[str], delay: float = 1.0) -> List[SubmitResult]:
        """Submit indexing requests for a list of URLs with a delay."""
        results: List[SubmitResult] = []
        total = len(urls)
        for i, url in enumerate(urls, 1):
            logger.info("[%d/%d] Submitting %s", i, total, url)
            result = self.submit_for_indexing(url)
            results.append(result)
            logger.info(
                "       ↳ %s",
                "✅ Submitted" if result.success else f"❌ {result.message}",
            )
            if i < total:
                time.sleep(delay)
        return results
