import json
from analysis.models import DocumentAnalytics
from datetime import datetime
import re

IMPLICATION_TEMPLATES = {
    "THRESHOLD_TIGHTENING": "Banks must maintain higher {subject} than previously required.",
    "THRESHOLD_LOOSENING": "Banks may reduce {subject} from current levels.",
    "DEADLINE_COMPRESSION": "Compliance window has shortened \u2014 internal timelines must be revised.",
    "DEADLINE_EXTENSION": "Additional time granted for compliance with this requirement.",
    "REPORTING_FREQUENCY_INCREASE": "Reporting burden increases \u2014 systems and staff must accommodate more frequent submissions.",
    "NEW_REQUIREMENT": "This obligation did not exist in the previous version \u2014 new compliance process required.",
    "REQUIREMENT_REMOVAL": "This obligation has been removed \u2014 verify no downstream process depends on it.",
    "PENALTY_INCREASE": "Non-compliance cost has increased \u2014 escalate awareness to senior management.",
    "NEUTRAL": "Review clause {clause_id} for full context of this change.",
}

def generate_key_changes_fallback(analytics: DocumentAnalytics):
    changes = []
    
    for nc in analytics.numeric_changes:
        if nc.significance:
            subject = nc.label
            implication = IMPLICATION_TEMPLATES.get(nc.signal_type, IMPLICATION_TEMPLATES["NEUTRAL"]).format(subject=subject, clause_id=getattr(nc, 'clause_id', 'unknown'))
            
            # Use 'UNKNOWN: unknown' as a fallback if heading is not present. But we actually should use heading if available. We will assume nc.clause_id holds heading, or we structure it generically
            # We'll use the precise fallback format requested:
            # {regulatory_subject}: {what_it_governs} changed from {old_value}{unit} to {new_value}{unit} ({direction}, {delta_pct:+.1f}%). {one_line_implication}.
            if hasattr(nc, 'regulatory_subject'):
                reg_subj = nc.regulatory_subject
                governs = nc.what_it_governs
            else:
                reg_subj = "Clause update"
                governs = subject
            
            snt = f"{reg_subj}: {governs} changed from {nc.old_value}{nc.unit} to {nc.new_value}{nc.unit} ({nc.direction.lower()}, {nc.delta_pct:+.1f}%). {implication}"
            changes.append(snt)

    if not changes:
        for ca in sorted(analytics.top_clauses, key=lambda x: x.severity_score, reverse=True)[:3]:
            if ca.status == "MODIFIED" and ca.word_change_ratio > 0.05:
                added_words = [w for w in ca.diff_tokens if w.startswith("+ ")]
                if added_words:
                    sample = " ".join(w[2:] for w in added_words[:8])
                    changes.append(f"Clause {ca.new_clause.id}: new language added \u2014 \"{sample}{'...' if len(added_words) > 8 else ''}\"")

        added_clauses = [ca for ca in analytics.top_clauses if ca.status == "ADDED"]
        if added_clauses:
            changes.append(f"{len(added_clauses)} new clause(s) added: {', '.join(ca.new_clause.id for ca in added_clauses[:3])}")

        deleted_clauses = [ca for ca in analytics.top_clauses if ca.status == "DELETED"]
        if deleted_clauses:
            changes.append(f"{len(deleted_clauses)} clause(s) removed: {', '.join(ca.old_clause.id for ca in deleted_clauses[:3])}")

        if abs(analytics.avg_readability_delta) > 1.5:
            direction = "more complex" if analytics.avg_readability_delta > 0 else "simpler"
            changes.append(f"Document language became {direction} (Flesch-Kincaid grade level shifted by {analytics.avg_readability_delta:+.1f})")

        if analytics.modified_count > 0:
            changes.append(f"{analytics.modified_count} of {analytics.total_clauses} clauses structurally modified across {', '.join(analytics.all_industry_tags) or 'regulated entities'}")

    return changes if changes else ["No significant regulatory changes detected between versions."]

def generate_required_actions(analytics: DocumentAnalytics):
    actions = []
    
    numeric_changes = analytics.numeric_changes

    if any(nc.signal_type == "THRESHOLD_TIGHTENING" or nc.direction == "TIGHTENING" for nc in numeric_changes):
        actions.append("Review and adjust internal limits to comply with tightened thresholds before the effective date.")

    if any(nc.signal_type == "THRESHOLD_LOOSENING" or nc.direction == "LOOSENING" for nc in numeric_changes):
        actions.append("Assess whether relaxed limits create new operational opportunities; update credit/risk policies accordingly.")

    deadlines = []
    for ca in analytics.top_clauses:
        deadlines.extend(ca.deadlines)

    if any(di.urgency == "IMMEDIATE" for di in deadlines):
        earliest = min(deadlines, key=lambda d: str(d.parsed_date) if d.parsed_date else "9999-12-31")
        actions.append(f"Immediate action required: compliance deadline identified as {earliest.raw_text}.")

    if any(ca.status == "ADDED" for ca in analytics.top_clauses):
        actions.append("Review newly added clauses for obligations not present in the previous version.")

    if any(ca.status == "DELETED" for ca in analytics.top_clauses):
        actions.append("Confirm that deleted clauses do not leave existing processes without regulatory basis.")

    # Hardwired logic for NBFC tightening on Scheduled Commercial Banks
    is_tightening = any(nc.direction == "TIGHTENING" for nc in numeric_changes)
    is_provisioning = any("provision" in str(nc.label).lower() for nc in numeric_changes)
    has_scb = "Scheduled Commercial Banks" in analytics.all_industry_tags
    if is_tightening and is_provisioning and has_scb:
        actions.append("Scheduled Commercial Banks must increase provisioning on standard NBFC exposures as required by the modified clause. Update credit risk models, RWA calculations, and capital adequacy reporting to reflect the higher provisioning floor.")
        actions.append("Review all existing NBFC financing arrangements for compliance with updated provisioning norms. Portfolios currently provisioned at lower rates require immediate upward adjustment.")
    elif has_scb:
        actions.append("Circulate updated circular to credit, risk, and compliance teams within scheduled commercial bank operations.")

    if "NBFCs" in analytics.all_industry_tags:
        actions.append("Update NBFC-specific compliance checklists and board reporting formats.")

    if not actions:
        actions.append("Review modified clauses and update internal policy documentation to reflect current regulatory language.")

    return actions[:6]

def generate_fallback_brief(analytics: DocumentAnalytics) -> str:
    source_name = analytics.circular_number if analytics.circular_number and analytics.circular_number != "UNKNOWN" else "RBI Master Circular"
    
    top_change = max(analytics.numeric_changes, key=lambda nc: getattr(nc, 'delta_pct', 0) if nc.significance else 0, default=None)
    modified_pct = int(analytics.modified_count / max(analytics.total_clauses, 1) * 100)
    
    # Do not use top_change if it is not actually a numeric object with delta_pct or is falsy significance
    if not isinstance(top_change, type(analytics.numeric_changes[0])) if analytics.numeric_changes else True:
         top_change = None
    elif not getattr(top_change, 'significance', False):
         top_change = None

    if top_change:
        direction_str = 'tightened' if top_change.direction == 'TIGHTENING' else 'relaxed' if top_change.direction == 'LOOSENING' else 'updated'
        lead = (
            f"RBI has updated the {source_name}, effective {analytics.earliest_deadline or 'immediately'}. "
            f"The most significant change is to {top_change.label}: "
            f"the requirement moves from {top_change.old_value}{top_change.unit} to "
            f"{top_change.new_value}{top_change.unit} "
            f"({direction_str}). "
            f"{analytics.modified_count} of {analytics.total_clauses} clauses were modified."
        )
    else:
        lead = (
            f"RBI has updated the {source_name}, effective {analytics.earliest_deadline or 'date of circular'}. "
            f"{analytics.modified_count} of {analytics.total_clauses} clauses were modified "
            f"({modified_pct}% of document). "
            f"No numeric threshold changes above significance threshold were detected \u2014 "
            f"changes are primarily structural or textual."
        )

    industry_str = ", ".join(analytics.all_industry_tags) or "all regulated entities"
    summary = f"{lead} Affected entities: {industry_str}."
        
    key_changes = generate_key_changes_fallback(analytics)
    actions = analytics.required_actions if analytics.required_actions else generate_required_actions(analytics)
    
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
