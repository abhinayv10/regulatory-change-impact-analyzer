from analysis.models import ClauseAlignment, RiskSignal
import re

INDUSTRY_TAGS = {
    "mutual fund": "Mutual Funds",
    "nbfc": "NBFCs",
    "stock broker": "Stock Brokers",
    "commercial bank": "Scheduled Commercial Banks",
    "insurance": "Insurance Companies",
    "listed compan": "Listed Companies",
    "depositor": "Depositories",
    "portfolio manager": "Portfolio Managers",
    "investment adviser": "Investment Advisers",
    "foreign portfolio investor": "FPIs",
    "fpi": "FPIs",
    "payment bank": "Payment Banks",
    "primary dealer": "Primary Dealers"
}

def assign_industry_tags(text: str) -> list[str]:
    tags = set()
    text_lower = text.lower()
    for key, tag in INDUSTRY_TAGS.items():
        if key in text_lower:
            tags.add(tag)
    return list(tags)

def classify_numeric_change(change):
    # The differ already applies label-aware direction logic (e.g. a lowered
    # exposure *limit* is TIGHTENING, not LOOSENING). Only fill in a direction
    # for changes it left generic — never overwrite a resolved one.
    if change.direction in ("TIGHTENING", "LOOSENING"):
        return
    # Heuristic based on units
    if change.unit in ["days", "months", "years"]:
        if change.delta < 0:
            change.direction = "TIGHTENING"
            change.signal_type = "Deadline Compression"
        else:
            change.direction = "LOOSENING"
            change.signal_type = "Deadline Extension"
    elif change.unit == "%" or "₹" in change.unit:
        # Assuming higher capital/margin is tightening
        if change.delta > 0:
            change.direction = "TIGHTENING"
            change.signal_type = "Threshold Increase"
        else:
            change.direction = "LOOSENING"
            change.signal_type = "Threshold Decrease"
    else:
        change.direction = "NEUTRAL"
        change.signal_type = "Numeric Modification"

def fingerprint_alignment(alignment: ClauseAlignment):
    if alignment.status == "UNCHANGED":
        return
        
    text = alignment.new_clause.text if alignment.new_clause else alignment.old_clause.text
    alignment.industry_tags = assign_industry_tags(text)
    
    for nc in alignment.numeric_changes:
        classify_numeric_change(nc)
        
def generate_risk_signals(alignment: ClauseAlignment) -> list[RiskSignal]:
    signals = []
    new_cid = alignment.new_clause.id if alignment.new_clause else "N/A"
    
    for nc in alignment.numeric_changes:
        if nc.significance:
            desc = f"{nc.signal_type}: Changed from {nc.old_value} to {nc.new_value} (Change: {nc.delta_pct:.1f}%). Direction: {nc.direction}."
            severity = 9 if nc.direction == "TIGHTENING" else 5
            signals.append(RiskSignal(
                signal_type=nc.signal_type,
                clause_id=new_cid,
                description=desc,
                severity=severity
            ))
            
    for dl in alignment.deadlines:
        if dl.urgency in ["IMMEDIATE", "NEAR"]:
            signals.append(RiskSignal(
                signal_type="Approaching Deadline",
                clause_id=new_cid,
                description=f"Requirement timeline: {dl.raw_text} ({dl.urgency})",
                severity=8 if dl.urgency == "IMMEDIATE" else 6
            ))
            
    if alignment.complexity_increase:
        signals.append(RiskSignal(
            signal_type="Complexity Increase",
            clause_id=new_cid,
            description="Reading complexity increased significantly (>2 grade levels).",
            severity=4
        ))
        
    return signals
