import json
from analysis.models import DocumentAnalytics
from datetime import datetime

def generate_key_changes_fallback(analytics: DocumentAnalytics):
    changes = []

    # 1. Report the top 3 clauses by severity with their actual change content
    for ca in sorted(analytics.top_clauses, key=lambda x: x.severity_score, reverse=True)[:3]:
        if ca.status == "MODIFIED" and ca.word_change_ratio > 0.05:
            added_words = [w for w in ca.diff_tokens if w.startswith("+ ")]
            if added_words:
                sample = " ".join(w[2:] for w in added_words[:8])
                changes.append(f"Clause {ca.new_clause.id}: new language added \u2014 \"{sample}{'...' if len(added_words) > 8 else ''}\"")

    # 2. Report any ADDED clauses
    added_clauses = [ca for ca in analytics.top_clauses if ca.status == "ADDED"]
    if added_clauses:
        changes.append(f"{len(added_clauses)} new clause(s) added: {', '.join(ca.new_clause.id for ca in added_clauses[:3])}")

    # 3. Report any DELETED clauses
    deleted_clauses = [ca for ca in analytics.top_clauses if ca.status == "DELETED"]
    if deleted_clauses:
        changes.append(f"{len(deleted_clauses)} clause(s) removed: {', '.join(ca.old_clause.id for ca in deleted_clauses[:3])}")

    # 4. Report readability shift if significant
    if abs(analytics.avg_readability_delta) > 1.5:
        direction = "more complex" if analytics.avg_readability_delta > 0 else "simpler"
        changes.append(f"Document language became {direction} (Flesch-Kincaid grade level shifted by {analytics.avg_readability_delta:+.1f})")

    # 5. Report overall structural change
    if analytics.modified_count > 0:
        changes.append(f"{analytics.modified_count} of {analytics.total_clauses} clauses structurally modified across {', '.join(analytics.all_industry_tags) or 'regulated entities'}")

    return changes if changes else ["No significant regulatory changes detected between versions."]

def generate_required_actions(analytics: DocumentAnalytics):
    actions = []
    
    numeric_changes = []
    for ca in analytics.top_clauses:
        numeric_changes.extend(ca.numeric_changes)

    if any(nc.signal_type == "THRESHOLD_TIGHTENING" or nc.direction == "TIGHTENING" for nc in numeric_changes):
        actions.append("Review and adjust internal limits to comply with tightened thresholds before the effective date.")

    if any(nc.signal_type == "THRESHOLD_LOOSENING" or nc.direction == "LOOSENING" for nc in numeric_changes):
        actions.append("Assess whether relaxed limits create new operational opportunities; update credit/risk policies accordingly.")

    deadlines = []
    for ca in analytics.top_clauses:
        deadlines.extend(ca.deadlines)

    if any(di.urgency == "IMMEDIATE" for di in deadlines):
        earliest = min(deadlines, key=lambda d: d.parsed_date or "9999-12-31")
        actions.append(f"Immediate action required: compliance deadline identified as {earliest.raw_text}.")

    if any(ca.status == "ADDED" for ca in analytics.top_clauses):
        actions.append("Review newly added clauses for obligations not present in the previous version.")

    if any(ca.status == "DELETED" for ca in analytics.top_clauses):
        actions.append("Confirm that deleted clauses do not leave existing processes without regulatory basis.")

    if "Scheduled Commercial Banks" in analytics.all_industry_tags:
        actions.append("Circulate updated circular to credit, risk, and compliance teams within scheduled commercial bank operations.")

    if "NBFCs" in analytics.all_industry_tags:
        actions.append("Update NBFC-specific compliance checklists and board reporting formats.")

    if not actions:
        actions.append("Review modified clauses and update internal policy documentation to reflect current regulatory language.")

    return actions[:6]

def generate_fallback_brief(analytics: DocumentAnalytics) -> str:
    source_name = analytics.circular_number if analytics.circular_number and analytics.circular_number != "UNKNOWN" else "RBI Master Circular"
    summary = f"The {analytics.source} has issued circular '{analytics.title}' (Ref: {source_name}). " 
    pct = analytics.overall_change_ratio * 100
    summary += f"This update modifies {analytics.count_modified} of {analytics.total_clauses} total clauses \u2014 {pct:.0f}% of document content changed. "
    if analytics.high_sig_numeric_count > 0:
        summary += f"There are {analytics.high_sig_numeric_count} highly significant numeric threshold or deadline changes."
        
    key_changes = generate_key_changes_fallback(analytics)
    actions = generate_required_actions(analytics)
    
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
