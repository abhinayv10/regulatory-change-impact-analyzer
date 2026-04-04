import textstat
from analysis.models import ClauseAlignment

def evaluate_readability(alignment: ClauseAlignment):
    if alignment.status == "UNCHANGED":
        return
        
    old_score = 0.0
    new_score = 0.0
    
    if alignment.old_clause:
        old_score = textstat.flesch_kincaid_grade(alignment.old_clause.text)
    if alignment.new_clause:
        new_score = textstat.flesch_kincaid_grade(alignment.new_clause.text)
        
    delta = new_score - old_score
    alignment.readability_delta = delta
    
    if alignment.old_clause and alignment.new_clause:
        if delta > 2.0:
            alignment.complexity_increase = True
