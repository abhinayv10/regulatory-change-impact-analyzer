from bs4 import BeautifulSoup
from typing import List, Dict, Any
from monitor.base_scraper import BaseScraper
import datetime

class RBIScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.index_url = "https://rbi.org.in/Scripts/BS_CircularIndexDisplay.aspx"
        
    def fetch_index(self) -> List[Dict[str, Any]]:
        try:
            response = self.fetch_with_backoff(self.index_url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            circulars = []
            # Simplified generic parsing for RBI tables
            # Real parsing requires precise class identifiers which change frequently
            tables = soup.find_all('table', class_='tablebg')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    cols = row.find_all('td')
                    if len(cols) >= 3:
                        date_str = cols[0].get_text(strip=True)
                        link_tag = cols[1].find('a')
                        if link_tag:
                            title = link_tag.get_text(strip=True)
                            url = link_tag['href']
                            if url.startswith('/'):
                                url = "https://rbi.org.in" + url
                            circulars.append({
                                "source": "RBI",
                                "circular_number": "RBI/UNKNOWN", # would be extracted via regex
                                "title": title,
                                "release_date": date_str,
                                "pdf_url": url
                            })
            return circulars
        except Exception as e:
            print(f"RBI Scraper failed: {e}")
            return []
