import streamlit as st
from ui.tab_manual import render_tab_manual
from ui.tab_diff import render_tab_diff
from ui.tab_brief import render_tab_brief
from ui.tab_monitor import render_tab_monitor
from intelligence.database import init_db

st.set_page_config(
    page_title="Regulatory Change Impact Analyzer",
    page_icon="⚖️",
    layout="wide"
)

def main():
    init_db()
    st.title("Regulatory Change Impact Analyzer")
    st.markdown("Automated comparison and impact generation for RBI and SEBI circulars.")
    
    if "current_analytics" not in st.session_state:
        st.session_state.current_analytics = None
    if "current_brief" not in st.session_state:
        st.session_state.current_brief = None
    if "current_alignments" not in st.session_state:
        st.session_state.current_alignments = []

    tab1, tab2, tab3, tab4 = st.tabs([
        "Manual Analysis", 
        "Clause Diff Viewer", 
        "Impact Brief & Export", 
        "Monitor & Intelligence"
    ])
    
    with tab1:
        render_tab_manual()
    with tab2:
        render_tab_diff()
    with tab3:
        render_tab_brief()
    with tab4:
        render_tab_monitor()

if __name__ == "__main__":
    main()
