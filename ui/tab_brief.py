import streamlit as st
from export.pdf_exporter import generate_brief_pdf

def render_tab_brief():
    st.header("Executive Impact Brief")
    
    if "current_brief" not in st.session_state or not st.session_state.current_brief:
        st.info("No brief available. Please run an analysis.")
        return
        
    brief = st.session_state.current_brief
    an = st.session_state.current_analytics
    
    urgency = brief.get("urgency", "MEDIUM")
    color = "red" if urgency == "CRITICAL" else "orange" if urgency == "HIGH" else "blue" if urgency == "MEDIUM" else "green"
    
    st.markdown(f"### Urgency: :{color}[{urgency}]")
    st.caption(brief.get("urgency_rationale", ""))
    
    st.subheader("Summary")
    st.write(brief.get("summary", ""))
    
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Key Changes")
        for kc in brief.get("key_changes", []):
            st.markdown(f"- {kc}")
            
    with col2:
        st.subheader("Required Actions")
        for act in brief.get("actions_required", []):
            st.markdown(f"- [ ] {act}")
            
    st.subheader("Metadata")
    st.write(f"**Affected Industries:** {', '.join(brief.get('affected_industries', []))}")
    st.write(f"**Effective Date:** {brief.get('effective_date', 'Not explicitly detected')}")
    
    st.divider()
    
    pdf_bytes = generate_brief_pdf(brief, an)
    st.download_button(
        label="Download Impact Brief (PDF)",
        data=pdf_bytes,
        file_name="impact_brief.pdf",
        mime="application/pdf",
        type="primary"
    )
