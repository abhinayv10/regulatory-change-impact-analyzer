import networkx as nx
import re
from intelligence.database import get_all_circulars

CITATION_PATTERNS = [
    r'(?:SEBI/\w+/[A-Z0-9/-]+)',
    r'(?:RBI/\d{4}-\d{2}/\d+)',
    r'(?:RBI/[A-Z0-9/-]+)',
    r'(?:circular dated\s+\d{1,2}[\s\./-][A-Za-z]+[\s\./-]\d{2,4})'
]

def build_citation_graph() -> nx.DiGraph:
    circulars = get_all_circulars()
    G = nx.DiGraph()
    
    # Add nodes
    for c in circulars:
        G.add_node(c['circular_number'], title=c['title'], date=c['release_date'])
        
    # Add edges
    for c in circulars:
        text = c.get('full_text', '')
        if not text:
            continue
            
        found_citations = set()
        for pattern in CITATION_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for m in matches:
                found_citations.add(m.group(0).strip())
                
        # Link to existing nodes if citation matches exactly
        for citation in found_citations:
            if G.has_node(citation) and citation != c['circular_number']:
                G.add_edge(c['circular_number'], citation)
                
    return G

def get_pagerank_scores() -> dict:
    G = build_citation_graph()
    if len(G) == 0:
        return {}
        
    # higher alpha means more weight on citations
    try:
        pr = nx.pagerank(G, alpha=0.85)
        
        # normalize to be a multiplier around 1.0 (0.8 to 1.5)
        if not pr:
            return {}
        
        min_pr = min(pr.values())
        max_pr = max(pr.values())
        
        if max_pr == min_pr:
            return {k: 1.0 for k in pr.keys()}
            
        normalized = {}
        for k, v in pr.items():
            # scale between 0.8 and 1.5
            norm = 0.8 + ((v - min_pr) / (max_pr - min_pr)) * 0.7
            normalized[k] = norm
            
        return normalized
    except Exception:
        return {}

def get_circular_pagerank_multiplier(circular_number: str) -> float:
    scores = get_pagerank_scores()
    return scores.get(circular_number, 1.0)
