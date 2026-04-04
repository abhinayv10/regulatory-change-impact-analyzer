from abc import ABC, abstractmethod
from typing import List, Dict, Any
import time
import requests
import logging

class BaseScraper(ABC):
    def __init__(self):
        self.retries = 3
        self.delays = [2, 4, 8]
        
    def fetch_with_backoff(self, url: str) -> requests.Response:
        for i in range(self.retries):
            try:
                response = requests.get(url, timeout=10)
                response.raise_for_status()
                return response
            except requests.RequestException as e:
                logging.warning(f"Request failed for {url}: {e}. Retrying in {self.delays[i]}s...")
                time.sleep(self.delays[i])
        raise requests.RequestException(f"Failed to fetch {url} after {self.retries} retries.")

    @abstractmethod
    def fetch_index(self) -> List[Dict[str, Any]]:
        """
        Returns a list of dictionaries with keys:
        - source
        - circular_number
        - title
        - release_date
        - pdf_url
        """
        pass
