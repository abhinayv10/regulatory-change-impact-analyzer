import streamlit as st
import difflib
import re
from typing import Tuple, List
from analysis.differ import STOP_WORDS

def extract_metadata(text: str) -> Tuple[str, List[str]]:
    lines = text.split('\n')
    metadata = []
    content = []
    
    header_patterns = [r'(?:RBI/\d{4}-\d{2}/\d+)', r'(?:DOR\.CRE\.REC\..*)', r'(?:DBOD\..*)', r'(?:DNBR\..*)']
    sig_patterns = [r'(?i)Yours faithfully', r'(?i)Chief General Manager', r'(?i)Deputy Governor', r'(?i)\bEncl\b', r'(?i)Madam', r'(?i)Dear Sir']
    
    for line in lines:
        is_meta = False
        for p in header_patterns + sig_patterns:
            if re.search(p, line):
                is_meta = True
                break
        if is_meta:
            metadata.append(line.strip())
        else:
            content.append(line)
            
    return " ".join(content), metadata

def render_diff_html(old_text: str, new_text: str) -> str:
    old_tokens = old_text.split()
    new_tokens = new_text.split()
    diff = list(difflib.ndiff(old_tokens, new_tokens))
    
    html = []
    unchanged_queue = []
    
    def flush_unchanged():
        if not unchanged_queue: return
        if len(unchanged_queue) > 8:
            html.append(f"<span style='color: #888;'>[... {len(unchanged_queue)} words unchanged ...]</span>")
        else:
            for t in unchanged_queue:
                html.append(f"<span>{t}</span>")
        unchanged_queue.clear()
        
    for token in diff:
        marker = token[:2]
        word = token[2:]
        word_clean = word.strip().lower()
        
        is_noise = False
        if len(word_clean) <= 1:
            is_noise = True
        elif word_clean in STOP_WORDS:
            is_noise = True
        elif re.search(r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}', word_clean):
            is_noise = True
            
        if marker == "+ ":
            flush_unchanged()
            if not is_noise:
                html.append(f"<span style='background-color: #d4edda; color: #155724; padding: 2px; border-radius: 3px;'>{word}</span>")
        elif marker == "- ":
            flush_unchanged()
            if not is_noise:
                html.append(f"<span style='background-color: #f8d7da; color: #721c24; text-decoration: line-through; padding: 2px; border-radius: 3px;'>{word}</span>")
        elif marker == "  ":
            unchanged_queue.append(word)
            
    flush_unchanged()
    return " ".join(html)

def generate_clause_summary(a) -> str:
    s_mod = 0
    s_add = 0
    if a.status == "MODIFIED":
        rt = a.word_change_ratio
        s_mod = max(1, int(rt * 10)) 
    elif a.status == "ADDED":
        if a.new_clause:
            s_add = max(1, len(a.new_clause.text.split('.')) - 1)
        
    parts = []
    if s_mod: parts.append(f"{s_mod} sentences modified")
    if s_add: parts.append(f"{s_add} sentences added")
    
    summary = ", ".join(parts) + "."
    if summary == ".": summary = "Content significantly changed."
    
    if a.numeric_changes:
        sig_nc = [nc for nc in a.numeric_changes if nc.significance]
        if sig_nc:
            nc = sig_nc[0]
            summary += f" Key change: {nc.label} changed from {nc.old_value} to {nc.new_value}."
            
    return summary

def render_tab_diff():
    st.header("Clause-Level Diff Viewer")
    
    if "current_alignments" not in st.session_state or not st.session_state.current_alignments:
        st.info("No analysis data available. Please run an analysis in the Manual or Monitor tab first.")
        return
        
    alignments = st.session_state.current_alignments
    changed_alignments = [a for a in alignments if a.status != "UNCHANGED"]
    
    st.write(f"Displaying {len(changed_alignments)} modified, added, or deleted clauses, sorted by Severity.")
    
    for a in changed_alignments:
        cid = a.new_clause.id if a.new_clause else a.old_clause.id
        sev = a.severity_score
        color = "red" if sev > 70 else "orange" if sev > 40 else "gray"
        
        with st.expander(f"Clause {cid} | Status: {a.status} | Severity: {sev:.1f}"):
            st.markdown(f"**Severity:** :{color}[{sev:.1f}/100]")
            
            summary = generate_clause_summary(a)
            st.info(f"**Insight:** {summary}")
            
            if a.status in ["MODIFIED", "ADDED"]:
                old_text = a.old_clause.text if a.old_clause else ""
                new_text = a.new_clause.text if a.new_clause else ""
                
                old_stripped, old_meta = extract_metadata(old_text)
                new_stripped, new_meta = extract_metadata(new_text)
                
                if old_meta or new_meta:
                    st.caption("Document metadata (excluded from diff):")
                    st.caption(" | ".join(old_meta + new_meta))
                
                st.markdown("**Diff:**")
                diff_html = render_diff_html(old_stripped, new_stripped)
                st.markdown(diff_html, unsafe_allow_html=True)
                
                if a.numeric_changes:
                    st.markdown("**Numeric & Threshold Changes:**")
                    for nc in a.numeric_changes:
                        sig = "⚠️ HIGH SIG" if nc.significance else "Standard"
                        st.write(f"- {nc.old_value} ➔ **{nc.new_value}** ({nc.direction}) [{sig}]")
                
                if getattr(a, 'complexity_increase', False):
                    st.warning(f"Complexity Increase Detected (Grade level jumped +{a.readability_delta:.1f})")
                    
            elif a.status == "DELETED":
                st.markdown("**Deleted Text:**")
                st.error(a.old_clause.text)
