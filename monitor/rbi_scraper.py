import re
from typing import List, Dict, Any, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from monitor.base_scraper import BaseScraper, first_match


class RBIScraper(BaseScraper):
    """Index to RBI Circulars. Checked against the live page on 10 Dec 2026:
    one table with class 'tablebg' and columns
    Circular Number | Date Of Issue | Department | Subject | Meant For.
    The link to each circular's page sits in the Circular Number cell."""

    BASE = "https://rbi.org.in/Scripts/"

    def __init__(self):
        super().__init__()
        self.index_url = self.BASE + "BS_CircularIndexDisplay.aspx"

    def parse_index(self, html: str) -> List[Dict[str, Any]]:
        soup = BeautifulSoup(html, "html.parser")
        circulars = []
        for table in soup.find_all("table", class_="tablebg"):
            for row in table.find_all("tr"):
                cols = row.find_all("td")
                if len(cols) < 4:
                    continue
                link = row.find("a", href=True)
                if not link:
                    continue
                circulars.append({
                    "source": "RBI",
                    "circular_number": cols[0].get_text(" ", strip=True),
                    "release_date": cols[1].get_text(strip=True),
                    "department": cols[2].get_text(strip=True),
                    "title": cols[3].get_text(" ", strip=True),
                    "detail_url": urljoin(self.BASE, link["href"]),
                    "pdf_url": None,
                })
        return circulars

    def text_url(self, item: Dict[str, Any]) -> Optional[str]:
        """HTML version of the circular (same Id as the index entry)."""
        m = re.search(r"[?&]Id=(\d+)", item["detail_url"])
        return f"{self.BASE}NotificationUser.aspx?Id={m.group(1)}&Mode=0" if m else None

    def fetch_text(self, item: Dict[str, Any]) -> Optional[str]:
        """Circular text from its HTML page. On 10 Dec 2026 rbidocs.rbi.org.in
        rejected scripted PDF downloads, while the HTML pages still loaded."""
        url = self.text_url(item)
        if not url:
            return None
        return self.parse_text(self.fetch_with_backoff(url).text)

    @staticmethod
    def parse_text(html: str) -> Optional[str]:
        soup = BeautifulSoup(html, "html.parser")
        body = soup.find("table", class_="td")  # circular body (inside tr.tablecontent2)
        if body is None:
            return None
        for br in body.find_all("br"):
            br.replace_with("\n")
        for block in body.find_all(["p", "tr", "div", "li"]):
            block.append("\n")
        lines = [re.sub(r"\s+", " ", ln).strip() for ln in body.get_text("").split("\n")]
        return "\n".join(ln for ln in lines if ln)

    def find_pdf_link(self, html: str) -> Optional[str]:
        # The circular itself; the page also links unrelated banner PDFs.
        return first_match(r"https://rbidocs\.rbi\.org\.in/rdocs/Notification/PDFs/[^\"'\s<>]+\.pdf", html)
