import json
from analysis.models import DocumentAnalytics
from pydantic import BaseModel, Field
from typing import List, Optional

class ImpactBrief(BaseModel):
    summary: str = Field(description="2-3 sentences summary of the change")
    key_changes: List[str] = Field(max_length=7, description="One per significant change")
    affected_industries: List[str]
    effective_date: Optional[str]
    actions_required: List[str] = Field(max_length=6, description="Concrete and specific actions")
    urgency: str = Field(description="CRITICAL / HIGH / MEDIUM / LOW")
    urgency_rationale: str = Field(description="One sentence rationale for the urgency")

def build_system_prompt() -> str:
    schema = ImpactBrief.model_json_schema()
    return f"""You are an expert regulatory compliance analyst.
Analyze the provided deterministic analytics objects heavily focusing on numeric threshold changes, deadlines, and risk signals.

CRITICAL INSTRUCTIONS:
- Do NOT describe changes to circular numbers, fiscal years, or document dates. 
- ONLY describe changes to regulatory thresholds, limits, ratios, timelines for compliance, and monetary amounts.
- Example Bad output: 'The circular number changed from 07 to 17.'
- Example Good output: 'The provisioning requirement for standard assets increased from 0.25% to 0.40%.'
- ONLY produce outputs like the Good example.
- SUMMARY RULE: Begin the summary with the single most important factual change: state what the regulatory requirement is, what it changed from, and what it changed to. Do not begin with phrases like 'The circular introduces changes to' or 'This update focuses on'. Begin with the subject, the old value, and the new value.
- REQUIRED FORMAT EXAMPLE: "RBI has raised the provisioning requirement on standard NBFC assets from 0.25% to 0.40%, effective April 24, 2024. This affects all Scheduled Commercial Banks financing NBFCs and requires upward revision of provisioning models and capital adequacy calculations."

You MUST output your response strictly as a valid JSON matching the following schema.
Do NOT include preamble, markdown fences, or extra text.

Schema:
{json.dumps(schema, indent=2)}
"""

def build_user_prompt(analytics: DocumentAnalytics) -> str:
    # Only pass analytics, NEVER raw text
    data = {
        "title": analytics.title,
        "source": analytics.source,
        "earliest_deadline": analytics.earliest_deadline,
        "affected_industries": analytics.all_industry_tags,
        "total_clauses_modified": analytics.count_modified,
        "overall_change_ratio": analytics.overall_change_ratio,
        "high_sig_numeric_count": analytics.high_sig_numeric_count,
        "risk_signals": [
            {
                "type": rs.signal_type,
                "description": rs.description,
                "severity": rs.severity
            } for rs in analytics.risk_signals
        ],
        "pagerank_score": analytics.pagerank_score
    }
    return json.dumps(data, indent=2)
