from typing import List, Dict, Any, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from monitor.base_scraper import BaseScraper, first_match


class SEBIScraper(BaseScraper):
    """SEBI circulars listing. Checked against the live page on 10 Dec 2026:
    the first table has two columns, Date | Title, and the title links to an
    HTML page that embeds the PDF (sebi_data/attachdocs/...pdf)."""

    BASE = "https://www.sebi.gov.in/"

    def __init__(self):
        super().__init__()
        self.index_url = self.BASE + "sebiweb/home/HomeAction.do?doListing=yes&sid=1&ssid=7&smid=0"

    def parse_index(self, html: str) -> List[Dict[str, Any]]:
        soup = BeautifulSoup(html, "html.parser")
        table = soup.find("table")
        if not table:
            return []
        circulars = []
        for row in table.find_all("tr"):
            cols = row.find_all("td")
            if len(cols) < 2:
                continue
            link = cols[1].find("a", href=True)
            if not link or link["href"].startswith("javascript"):
                continue
            href = urljoin(self.BASE, link["href"])
            circulars.append({
                "source": "SEBI",
                "circular_number": None,  # only printed inside the PDF
                "release_date": cols[0].get_text(strip=True),
                "title": link.get("title") or link.get_text(" ", strip=True),
                "detail_url": href,
                # A few entries link straight to a PDF.
                "pdf_url": href if href.lower().endswith(".pdf") else None,
            })
        return circulars

    def resolve_pdf_url(self, item: Dict[str, Any]) -> Optional[str]:
        if item.get("pdf_url"):
            return item["pdf_url"]
        return super().resolve_pdf_url(item)

    def find_pdf_link(self, html: str) -> Optional[str]:
        return first_match(r"https://www\.sebi\.gov\.in/sebi_data/attachdocs/[^\"'\s<>?&]+\.pdf", html)
