import yaml
from analysis.models import ClauseAlignment
from sklearn.feature_extraction.text import TfidfVectorizer
from typing import List

def load_scoring_config():
    try:
        with open('config.yaml', 'r') as f:
            config = yaml.safe_load(f)
            return config.get('scoring', {}), config.get('tfidf', {}).get('high_signal_terms', [])
    except Exception:
        return {
            "numeric_weight": 0.40,
            "deadline_weight": 0.25,
            "industry_weight": 0.20,
            "change_ratio_weight": 0.15
        }, []

def compute_tfidf_importance(alignments: List[ClauseAlignment], high_signal_terms: List[str]):
    corpus = []
    valid_alignments = []
    
    for a in alignments:
        text = ""
        if a.new_clause:
            text = a.new_clause.text
        elif a.old_clause:
            text = a.old_clause.text
            
        if text:
            corpus.append(text)
            valid_alignments.append(a)
            
    if not corpus:
        return
        
    vectorizer = TfidfVectorizer()
    try:
        tfidf_matrix = vectorizer.fit_transform(corpus)
        feature_names = vectorizer.get_feature_names_out()
        
        signal_indices = set()
        for term in high_signal_terms:
            if term in feature_names:
                signal_indices.add(list(feature_names).index(term))
                
        for i, a in enumerate(valid_alignments):
            row = tfidf_matrix.getrow(i)
            # Add bonus if top tfidf terms match high signal words
            score = 0.0
            for col in row.nonzero()[1]:
                if col in signal_indices:
                    score += row[0, col]
            a.tfidf_importance = min(score * 10, 10.0) # max 10 points bonus
    except ValueError:
        pass # empty corpus or stop words issue

def score_alignments(alignments: List[ClauseAlignment], pagerank_multiplier: float = 1.0):
    weights, signal_terms = load_scoring_config()
    compute_tfidf_importance(alignments, signal_terms)
    
    for a in alignments:
        if a.status == "UNCHANGED":
            a.severity_score = 0.0
            continue
            
        score = 0.0
        
        # 40 points for significance numeric changes
        if any(nc.significance for nc in a.numeric_changes):
            score += 40.0 * weights.get('numeric_weight', 0.4) * 2.5
            
        # 25 points for immediate deadlines
        if any(dl.urgency == "IMMEDIATE" for dl in a.deadlines):
            score += 25.0 * weights.get('deadline_weight', 0.25) * 4.0
        elif any(dl.urgency == "NEAR" for dl in a.deadlines):
            score += 15.0
            
        # 20 points for broad industry coverage (more tags = higher score)
        industry_score = min(len(a.industry_tags) * 5, 20.0)
        score += industry_score * weights.get('industry_weight', 0.20) * 5.0
        
        # 15 points for change ratio
        score += (a.word_change_ratio * 15.0) * weights.get('change_ratio_weight', 0.15) * 6.66
        
        # add TFIDF bonus
        score += a.tfidf_importance
        
        # apply PageRank multiplier capping at 100
        a.severity_score = min(score * pagerank_multiplier, 100.0)
