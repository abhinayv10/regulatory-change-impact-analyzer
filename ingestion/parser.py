import re
import pdfplumber
from collections import Counter
import ftfy
from ingestion.metadata import extract_title, extract_release_date, extract_circular_number
from analysis.models import ParsedDocument

def parse_pdf(file_path: str) -> ParsedDocument:
    pages_text = []
    
    with pdfplumber.open(file_path) as pdf:
        num_pages = len(pdf.pages)
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                pages_text.append(text)
                
    # Basic line splitting
    all_lines = []
    for page_text in pages_text:
        all_lines.append(page_text.split('\n'))
        
    # Find repeated header/footers (>60% of pages)
    line_counts = Counter()
    for rules in all_lines:
        for line in rules:
            line_counts[line.strip()] += 1
            
    header_footers = {line for line, count in line_counts.items() if count > len(all_lines) * 0.6 and len(line) > 0}
    
    cleaned_lines = []
    for lines in all_lines:
        for line in lines:
            stripped = line.strip()
            # Strip repeated headers/footers
            if stripped in header_footers:
                continue
            # Strip page numbers ^\s*\d+\s*$
            if re.match(r'^\s*\d+\s*$', stripped):
                continue
            cleaned_lines.append(stripped)
            
    # Normalize hyphenation breaks
    joined_text = ""
    for i, line in enumerate(cleaned_lines):
        if line.endswith('-'):
            joined_text += line[:-1]
        else:
            joined_text += line + " \n"
            
    # Collapse whitespace runs to single space and standardize dashes
    joined_text = re.sub(r'[ \t]+', ' ', joined_text)
    joined_text = re.sub(r'[\u2013\u2014]', '-', joined_text)  # map en/em to standard
    joined_text = joined_text.replace(' - ', ' \u2014 ').replace('- ', '\u2014 ').replace(' -', ' \u2014')
    # wait, standardization to em-dash requested
    joined_text = re.sub(r'--', '\u2014', joined_text)
    joined_text = joined_text.replace('-', '\u2014')
    
    joined_text = ftfy.fix_text(joined_text)
    
    raw_title = extract_title(joined_text)
    title = ftfy.fix_text(raw_title).strip()
    
    latin_chars = sum(1 for c in title if c.isascii() and c.isalpha())
    if len(title) > 0 and latin_chars / len(title) < 0.5:
        title = None
        
    circular_number = extract_circular_number(joined_text)
    
    if not title:
        lower_txt = joined_text.lower()
        lines = joined_text.split('\n')
        for line in lines[:10]:
            if re.search(r'master circular.*|master direction.*', line, re.IGNORECASE):
                title = line.strip()
                break
        if not title:
            for line in lines[:10]:
                if "bank finance" in line.lower() or "subject matter" in line.lower():
                    title = line.strip()
                    break
        if not title and circular_number:
            title = f"RBI Circular {circular_number}"
        if not title:
            title = "Regulatory Document"
            
    release_date = extract_release_date(joined_text)
    
    return ParsedDocument(
        title=title,
        release_date=release_date,
        circular_number=circular_number,
        full_text=joined_text,
        pages=num_pages
    )
