from dataclasses import dataclass, field
from typing import List, Optional, Literal

@dataclass
class ParsedDocument:
    title: str
    release_date: Optional[str]
    circular_number: Optional[str]
    full_text: str
    pages: int

@dataclass
class Clause:
    id: str
    heading: Optional[str]
    text: str
    depth: int
    page_hint: int

@dataclass
class NumericChange:
    label: str
    old_value: str
    new_value: str
    unit: str
    delta: float
    delta_pct: float
    direction: Literal["TIGHTENING", "LOOSENING", "NEUTRAL"]
    signal_type: str
    significance: bool
    clause_id: str = "unknown"

@dataclass
class DeadlineItem:
    raw_text: str
    parsed_date: Optional[str]
    clause_id: str
    urgency: Literal["IMMEDIATE", "NEAR", "STANDARD"]

@dataclass
class RiskSignal:
    signal_type: str
    clause_id: str
    description: str
    severity: int  # 1-10

@dataclass
class ClauseAlignment:
    old_clause: Optional[Clause]
    new_clause: Optional[Clause]
    match_score: float
    status: Literal["ADDED", "DELETED", "MODIFIED", "UNCHANGED"]
    
    # Analysis fields (populated in Layer 3)
    word_change_ratio: float = 0.0
    numeric_changes: List[NumericChange] = field(default_factory=list)
    deadlines: List[DeadlineItem] = field(default_factory=list)
    industry_tags: List[str] = field(default_factory=list)
    readability_delta: float = 0.0
    complexity_increase: bool = False
    severity_score: float = 0.0
    tfidf_importance: float = 0.0
    diff_tokens: List[str] = field(default_factory=list)

@dataclass
class DocumentAnalytics:
    source: str
    circular_number: str
    title: str
    release_date: str
    total_clauses_old: int
    total_clauses_new: int
    count_added: int
    count_deleted: int
    count_modified: int
    count_unchanged: int
    overall_change_ratio: float
    total_clauses: int = 0
    modified_count: int = 0
    top_clauses: List[ClauseAlignment] = field(default_factory=list)
    numeric_changes: List[NumericChange] = field(default_factory=list)
    required_actions: List[str] = field(default_factory=list)
    all_industry_tags: List[str] = field(default_factory=list)
    earliest_deadline: Optional[str] = None
    avg_readability_delta: float = 0.0
    average_readability_delta: float = 0.0
    high_sig_numeric_count: int = 0
    signal_counts: dict = field(default_factory=dict)
    risk_signals: List[RiskSignal] = field(default_factory=list)
    pagerank_score: float = 1.0
