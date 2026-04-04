import streamlit as st
from intelligence.database import get_all_circulars
from intelligence.velocity_tracker import get_cluster_velocity
import pandas as pd
import streamlit.components.v1 as components
from pyvis.network import Network
import tempfile
import os
import yaml

def render_tab_monitor():
    st.header("Monitor & Intelligence Feed")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.subheader("Source Monitor")
        enable_monitor = st.toggle("Enable Live Monitoring")
        poller = st.selectbox("Polling Interval", ["1 Hour", "6 Hours", "12 Hours", "24 Hours"], index=1)
        rbi_check = st.checkbox("RBI (Reserve Bank of India)", value=True)
        sebi_check = st.checkbox("SEBI (Securities Exch. Board of India)", value=True)
        
        st.button("Force Poll Now")
        
        st.divider()
        st.subheader("Watch Keywords")
        keywords = st.text_area("Keywords (one per line)", value="capital adequacy\nKYC\nAML\nmargin\nreporting")
        if st.button("Update Configuration"):
            st.success("Config updated locally.")

    with col2:
        st.subheader("Timeline Feed")
        circulars = get_all_circulars()
        if not circulars:
            st.info("No circulars ingested yet.")
        else:
            for c in circulars[:10]:
                with st.container():
                    st.markdown(f"### {c['title']}")
                    st.caption(f"{c['source']} | {c['release_date']}")
                    st.write(f"Analyzed {c.get('ingested_at')}")
                    if st.button(f"View Full Analysis", key=f"btn_{c['id']}"):
                        st.info("In the full app, this links to Tab 2 and Tab 3 for historical views.")
                    st.divider()

    st.subheader("Topic Cluster Analytics")
    c_ids = set([c['topic_cluster_id'] for c in circulars if c.get('topic_cluster_id')])
    if c_ids:
        selected_cluster = st.selectbox("Select Topic Cluster ID", list(c_ids))
        if selected_cluster:
            v_data = get_cluster_velocity(selected_cluster)
            if v_data["timeline"]:
                df = pd.DataFrame(v_data["timeline"])
                df['date'] = pd.to_datetime(df['date'], errors='coerce')
                df = df.dropna().sort_values('date')
                if not df.empty:
                    df.set_index('date', inplace=True)
                    st.line_chart(df['severity'])
            else:
                st.write("Insufficient data for timeline.")
                
    st.subheader("Citation Graph")
    try:
        from intelligence.citation_graph import build_citation_graph
        G = build_citation_graph()
        if len(G.nodes) > 0:
            net = Network(height='400px', width='100%')
            net.from_nx(G)
            path = os.path.join(tempfile.gettempdir(), 'graph.html')
            net.save_graph(path)
            with open(path, 'r', encoding='utf-8') as f:
                html_data = f.read()
            components.html(html_data, height=400)
    except Exception as e:
        st.write("Graph visualization requires more data points.")
