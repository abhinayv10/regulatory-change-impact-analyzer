from bs4 import BeautifulSoup
from typing import List, Dict, Any
from monitor.base_scraper import BaseScraper
import datetime

class SEBIScraper(BaseScraper):
    def __init__(self):
        super().__init__()
        self.index_url = "https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=1&ssid=7&smid=0"
        
    def fetch_index(self) -> List[Dict[str, Any]]:
        try:
            response = self.fetch_with_backoff(self.index_url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            circulars = []
            table = soup.find('table')
            if not table:
                return []
                
            rows = table.find_all('tr')
            for row in rows[1:]: # skip header
                cols = row.find_all('td')
                if len(cols) >= 3:
                    date_str = cols[0].get_text(strip=True)
                    link_tag = cols[1].find('a')
                    if link_tag:
                        title = link_tag.get_text(strip=True)
                        url = link_tag['href']
                        circulars.append({
                            "source": "SEBI",
                            "circular_number": "SEBI/UNKNOWN", # would be extracted via regex
                            "title": title,
                            "release_date": date_str,
                            "pdf_url": url
                        })
            return circulars
        except Exception as e:
            print(f"SEBI Scraper failed: {e}")
            return []
