"""Entry point of the decision support application.

Run from the repository root:
    streamlit run app/main.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from app import ui  # noqa: E402

st.set_page_config(page_title="RetailBank Credit DSS", page_icon=":material/account_balance:", layout="wide")
pages = [
    st.Page("views/executive_dashboard.py", title="Executive Dashboard",
            icon=":material/home:", url_path="dashboard", default=True),
    st.Page("views/loan_decision.py", title="Loan Assistant", icon=":material/auto_awesome:",
            url_path="loan-decision"),
    st.Page("views/policy_simulator.py", title="What-if Simulator", icon=":material/tune:",
            url_path="policy-simulator"),
    st.Page("views/early_warning.py", title="Early Warning", icon=":material/notifications:",
            url_path="early-warning"),
]
nav = st.navigation(pages)  # first, so deep links (/loan-decision) resolve before anything is drawn
ui.apply_css()
st.logo(str(ROOT / "app" / "assets" / "logo.svg"), size="large")

nav.run()
