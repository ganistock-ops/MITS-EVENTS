"""MCA Public Information collector stub.

Audit result: ACCESS RESTRICTED (HTTP 403 WAF on www.mca.gov.in).
Per strict compliance rules, automated scraping and WAF bypass are disabled.
"""

from __future__ import annotations

from typing import Any

from .source_base import BaseCollector, SourceHealth


class MCACollector(BaseCollector):
    source_id = "mca-public"
    source_name = "MCA Public Information"
    source_type = "Ministry Registry (Public Info)"
    official_url = "https://www.mca.gov.in/content/mca/global/en/home.html"
    raw_subdir = "mca"
    verification_notes = (
        "ACCESS RESTRICTED: HTTP 403 WAF observed during audit. Automated retrieval disabled per policy."
    )

    def collect(
        self,
        target_date: str | None = None,
        max_pages: int = 1,
    ) -> tuple[list[dict[str, Any]], SourceHealth]:
        return [], SourceHealth(
            source_id=self.source_id,
            source_name=self.source_name,
            source_type=self.source_type,
            official_url=self.official_url,
            accessibility_status="ACCESS RESTRICTED",
            last_successful_fetch=None,
            latest_publication_detected=None,
            records_collected=0,
            error_status="WARNING",
            last_error_message="Disabled after source audit: HTTP 403 Akamai WAF restriction.",
            phase2_verification_notes=self.verification_notes,
        )
