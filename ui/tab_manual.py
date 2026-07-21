import streamlit as st
import tempfile
import os
import json
import re
from ingestion.parser import parse_pdf
from analysis.segmenter import segment_text
from analysis.aligner import align_clauses
from analysis.differ import process_alignment
from analysis.fingerprinter import fingerprint_alignment, generate_risk_signals
from analysis.readability import evaluate_readability
from analysis.scorer import score_alignments
from analysis.models import DocumentAnalytics
from llm.fallback import generate_fallback_brief

def render_tab_manual():
    st.header("Manual File Analysis")
    
    col1, col2 = st.columns(2)
    with col1:
        file_old = st.file_uploader("Upload Previous Circular (PDF)", type="pdf", key="old_file")
    with col2:
        file_new = st.file_uploader("Upload New Circular (PDF)", type="pdf", key="new_file")
        
    llm_choice = st.selectbox("LLM Provider", ["Ollama (Local, Strict JSON)", "Fallback (Rule-based)"])
        
    if st.button("Run Full Pipeline Analysis", type="primary"):
        if not file_old or not file_new:
            st.error("Please upload both files.")
            return
            
        with st.spinner("Executing Layer 1: Ingestion & Parsing..."):
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as t_old:
                t_old.write(file_old.read())
                path_old = t_old.name
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as t_new:
                t_new.write(file_new.read())
                path_new = t_new.name
                
            doc_old = parse_pdf(path_old)
            doc_new = parse_pdf(path_new)
            
        with st.spinner("Executing Layer 2: Segmentation & Alignment..."):
            clauses_old = segment_text(doc_old.full_text)
            clauses_new = segment_text(doc_new.full_text)
            alignments = align_clauses(clauses_old, clauses_new)
            
        with st.spinner("Executing Layer 3: Analytical Diffing, NLP & Scoring..."):
            for a in alignments:
                process_alignment(a, doc_new.release_date)
                fingerprint_alignment(a)
                evaluate_readability(a)
                
            score_alignments(alignments)
            alignments.sort(key=lambda x: x.severity_score, reverse=True)
            
            # Aggregate Analytics
            all_signals = []
            all_tags = set()
            sig_numeric = 0
            
            for a in alignments:
                all_signals.extend(generate_risk_signals(a))
                all_tags.update(a.industry_tags)
                sig_numeric += sum(1 for nc in a.numeric_changes if nc.significance)
                
            mod_count = sum(1 for a in alignments if a.status in ["MODIFIED", "ADDED", "DELETED"])
            total_count = len(alignments)
            overall_ratio = mod_count / total_count if total_count > 0 else 0.0
            
            deltas = [a.readability_delta for a in alignments if a.status in ["MODIFIED", "ADDED"]]
            avg_read = sum(deltas) / len(deltas) if deltas else 0.0

            # Calculate effective date
            effective_date = None
            doc_text = " ".join([c.text for c in clauses_new])[:800]
            if re.search(r'instructions issued as on|consolidates all instructions|updated as on', doc_text[:500], re.IGNORECASE):
                rd_match = re.search(r'(?:April|May|June|July|August|September|October|November|December|January|February|March)\s+\d{1,2},?\s+\d{4}', doc_text, re.IGNORECASE)
                if rd_match:
                    effective_date = f"{rd_match.group(0).strip()} (date of circular \u2014 consolidation effective immediately)"

            if not effective_date:
                from analysis.differ import extract_document_effective_date
                effective_date = extract_document_effective_date(doc_new.full_text, doc_new.release_date)

            if not effective_date:
                all_dlines = []
                for a in alignments:
                    all_dlines.extend(a.deadlines)
                if all_dlines:
                    earliest = min(all_dlines, key=lambda d: str(d.parsed_date) if d.parsed_date else "9999-12-31")
                    effective_date = earliest.raw_text

            analytics = DocumentAnalytics(
                source="Regulator",
                circular_number=doc_new.circular_number or "UNKNOWN",
                title=doc_new.title,
                release_date=doc_new.release_date or "UNKNOWN",
                total_clauses_old=len(clauses_old),
                total_clauses_new=len(clauses_new),
                count_added=sum(1 for a in alignments if a.status=="ADDED"),
                count_deleted=sum(1 for a in alignments if a.status=="DELETED"),
                count_modified=sum(1 for a in alignments if a.status=="MODIFIED"),
                count_unchanged=sum(1 for a in alignments if a.status=="UNCHANGED"),
                overall_change_ratio=overall_ratio,
                total_clauses=total_count,
                modified_count=mod_count,
                avg_readability_delta=avg_read,
                average_readability_delta=avg_read,
                all_industry_tags=list(all_tags),
                high_sig_numeric_count=sig_numeric,
                risk_signals=sorted(all_signals, key=lambda x: x.severity, reverse=True),
                top_clauses=sorted(alignments, key=lambda x: x.severity_score, reverse=True)[:10],
                numeric_changes=[],
                earliest_deadline=effective_date
            )
            
            # Post-hydrate numeric changes and required actions
            all_num_changes = []
            for a in alignments:
                all_num_changes.extend(a.numeric_changes)
            analytics.numeric_changes = all_num_changes
            analytics.high_sig_numeric_count = sum(1 for nc in all_num_changes if nc.significance)
            
            from llm.fallback import generate_required_actions
            analytics.required_actions = generate_required_actions(analytics)
            
        with st.spinner("Executing Layer 6: Synthesis..."):
            if "Fallback" in llm_choice:
                brief_json_str = generate_fallback_brief(analytics)
            else:
                # for robustness in testing, try fallback if ollama fails
                try:
                    from llm.ollama_provider import OllamaProvider
                    from llm.prompt_builder import build_system_prompt, build_user_prompt
                    provider = OllamaProvider()
                    brief_json_str = provider.generate(build_system_prompt(), build_user_prompt(analytics))
                    # parse test
                    json.loads(brief_json_str) 
                except Exception as e:
                    st.warning(f"Ollama failed ({e}). Using Fallback.")
                    brief_json_str = generate_fallback_brief(analytics)
                    
            brief_data = json.loads(brief_json_str)
            
        st.session_state.current_analytics = analytics
        st.session_state.current_alignments = alignments
        st.session_state.current_brief = brief_data
        
        # Cleanup
        os.remove(path_old)
        os.remove(path_new)
        
        st.success("Analysis Complete! View results in the other tabs.")

    if st.session_state.current_analytics:
        st.divider()
        st.subheader("High-Level Statistics")
        an = st.session_state.current_analytics
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Modified Clauses", an.count_modified)
        c2.metric("New Clauses", an.count_added)
        c3.metric("Deleted Clauses", an.count_deleted)
        c4.metric("High-Sig Numeric Changes", an.high_sig_numeric_count)
        
        st.write("**Affected Industries:**")
        st.write(" | ".join(an.all_industry_tags) if an.all_industry_tags else "None explicitly detected")
