import json
import streamlit as st

from app.ui_theme import apply_theme
from ml.db import ROOT

apply_theme("Retail Credit DSS")

if "active_threshold" not in st.session_state:
    thr_path = ROOT / "ml" / "models" / "threshold.json"
    st.session_state["active_threshold"] = (
        json.loads(thr_path.read_text())["profit_max"]["threshold"]
        if thr_path.exists()
        else 0.25
    )

st.title("Retail Credit Risk Decision Support System")
st.caption("Integrated analytics platform for portfolio monitoring, loan origination scoring, policy simulation, and early risk detection.")

st.info(f"Active Policy PD Threshold: **{st.session_state['active_threshold']:.2%}**")

st.divider()

c1, c2 = st.columns(2)
with c1:
    with st.container(border=True):
        st.subheader("Executive Dashboard")
        st.write("Monitor portfolio exposure, default rates, regional performance, and interactive OLAP analysis.")
    with st.container(border=True):
        st.subheader("Policy Simulator")
        st.write("Test approval thresholds against interest margin and LGD assumptions to maximize portfolio profit.")

with c2:
    with st.container(border=True):
        st.subheader("Loan Decision Assistant")
        st.write("Evaluate individual loan applications with predicted default probability, risk grades, and SHAP explanations.")
    with st.container(border=True):
        st.subheader("Early Warning Monitor")
        st.write("Track running loans showing early signs of financial deterioration and export follow-up watchlists.")