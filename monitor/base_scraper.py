from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import re
import time
import logging

import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (regulatory-change-impact-analyzer)"}


class BaseScraper(ABC):
    def __init__(self):
        self.retries = 3
        self.delays = [2, 4, 8]

    def fetch_with_backoff(self, url: str) -> requests.Response:
        for i in range(self.retries):
            try:
                response = requests.get(url, timeout=30, headers=HEADERS)
                response.raise_for_status()
                return response
            except requests.RequestException as e:
                logging.warning(f"Request failed for {url}: {e}. Retrying in {self.delays[i]}s...")
                time.sleep(self.delays[i])
        raise requests.RequestException(f"Failed to fetch {url} after {self.retries} retries.")

    def fetch_index(self) -> List[Dict[str, Any]]:
        """
        Returns a list of dictionaries with keys:
        - source
        - circular_number
        - title
        - release_date
        - detail_url   (the circular's web page)
        - pdf_url      (None until resolve_pdf_url is called)
        """
        try:
            response = self.fetch_with_backoff(self.index_url)
        except Exception as e:
            logging.error(f"{self.__class__.__name__} failed: {e}")
            return []
        return self.parse_index(response.text)

    def resolve_pdf_url(self, item: Dict[str, Any]) -> Optional[str]:
        """Fetch the circular's web page and find the link to its PDF."""
        html = self.fetch_with_backoff(item["detail_url"]).text
        item["pdf_url"] = self.find_pdf_link(html)
        return item["pdf_url"]

    @abstractmethod
    def parse_index(self, html: str) -> List[Dict[str, Any]]:
        """Parse the listing page HTML (pure function, testable offline)."""

    @abstractmethod
    def find_pdf_link(self, html: str) -> Optional[str]:
        """Find the circular PDF link in a detail page (pure function)."""


def first_match(pattern: str, html: str) -> Optional[str]:
    m = re.search(pattern, html, re.IGNORECASE)
    return m.group(0) if m else None
