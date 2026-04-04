import re
from typing import Optional

DATE_PARENTS = [
    r'\b\d{1,2}[\s\./-](?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)[a-z]*[\s\./-]\d{2,4}\b',
    r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b'
]

CIRCULAR_NUM_PATTERNS = [
    r'(?:SEBI/\w+/[A-Z0-9/-]+)',
    r'(?:RBI/\d{4}-\d{2}/\d+)',
    r'(?:RBI/[A-Z0-9/-]+)'
]

def extract_release_date(text: str) -> Optional[str]:
    search_area = text[:500]
    for pattern in DATE_PARENTS:
        match = re.search(pattern, search_area, re.IGNORECASE)
        if match:
            return match.group(0).strip()
    return None

def extract_circular_number(text: str) -> Optional[str]:
    search_area = text[:1000]
    for pattern in CIRCULAR_NUM_PATTERNS:
        match = re.search(pattern, search_area, re.IGNORECASE)
        if match:
            return match.group(0).strip()
    return None

def extract_title(text: str) -> str:
    lines = text.split('\n')
    for line in lines:
        cleaned = line.strip()
        if cleaned and len(cleaned) > 5:
            return cleaned
    return "Untitled Document"
