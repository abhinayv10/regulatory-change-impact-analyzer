from analysis.models import DocumentAnalytics
import json

def generate_fallback_brief(analytics: DocumentAnalytics) -> str:
    source_name = analytics.circular_number if analytics.circular_number and analytics.circular_number != "UNKNOWN" else "RBI Master Circular"
    summary = f"The {analytics.source} has issued circular '{analytics.title}' (Ref: {source_name}). " 
    pct = analytics.overall_change_ratio * 100
    summary += f"This update modifies {analytics.count_modified} of {analytics.total_clauses_new} total clauses — {pct:.0f}% of document content changed. "
    if analytics.high_sig_numeric_count > 0:
        summary += f"There are {analytics.high_sig_numeric_count} highly significant numeric threshold or deadline changes."
        
    key_changes = []
    for rs in analytics.top_clauses:
        for nc in rs.numeric_changes:
            if nc.significance:
                snt = f"{nc.label}: requirement changed from {nc.old_value}{nc.unit} to {nc.new_value}{nc.unit} ({'+' if nc.delta > 0 else ''}{nc.delta_pct:.1f}%) — {nc.direction.lower().replace('_', ' ')}."
                key_changes.append(snt)
                
    if not key_changes:
        key_changes = ["Minor wording modifications detected with no major numeric shifts."]
        
    actions = []
    has_tightening = any("TIGHTENING" in rs.description for rs in analytics.risk_signals)
    has_immediate = any("IMMEDIATE" in rs.description for rs in analytics.risk_signals)
    
    if has_tightening:
        actions.append("Review tightened numeric thresholds against current internal limits.")
    if has_immediate:
        actions.append("Mobilize compliance team for immediate deadline (within 30 days).")
    actions.append("Update internal policy documents to reflect modified clauses.")
    
    max_severity = max([rs.severity for rs in analytics.risk_signals] + [0])
    if max_severity >= 8:
        urgency = "CRITICAL"
        rat = "Critical due to tightening thresholds or immediate deadlines."
    elif max_severity >= 5:
        urgency = "HIGH"
        rat = "High due to significant numeric modifications."
    else:
        urgency = "MEDIUM"
        rat = "Routine regulatory update with moderate to low severity changes."
        
    brief = {
        "summary": summary,
        "key_changes": key_changes,
        "affected_industries": analytics.all_industry_tags,
        "effective_date": analytics.earliest_deadline,
        "actions_required": actions,
        "urgency": urgency,
        "urgency_rationale": rat
    }
    return json.dumps(brief)
