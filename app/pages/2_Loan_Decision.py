import pandas as pd
import plotly.express as px
import streamlit as st

from app.services.data_service import get_loan_features
from app.ui_theme import SHAP_COLOR_MAP, apply_theme, style_fig
from ml.score import score_loan

apply_theme("Loan Decision Assistant")

st.title("Loan Decision Assistant")
st.caption("Individual credit risk scoring, risk grade assignment, and SHAP-based decision explainability.")

df = get_loan_features()
thr = float(st.session_state.get("active_threshold", 0.25))

sel_col, info_col = st.columns([1.5, 2.5])
with sel_col:
    loan_id = st.selectbox("Select Application (Loan ID)", df["loan_id"].tolist())
with info_col:
    st.info(f"Active Policy PD Threshold: **{thr:.2%}** (adjustable in *Policy Simulator*)")

row = df[df["loan_id"] == loan_id]
res = score_loan(row, top_k=6, threshold=thr)[0]

decision = res["decision"].upper()
is_approved = decision == "APPROVE"

c1, c2, c3, c4 = st.columns(4)
c1.metric("Predicted Default Prob (PD)", f"{res['pd']:.2%}")
c2.metric("Risk Grade", f"Grade {res['band']}")
c3.metric("Loan Amount", f"{float(row['amount'].iloc[0]):,.0f} CZK")
c4.metric(
    "Recommendation",
    "APPROVE" if is_approved else "REJECT",
    delta="Below threshold" if is_approved else "Above threshold",
    delta_color="normal" if is_approved else "inverse",
)

st.divider()

left, right = st.columns([1.6, 1])

with left:
    reasons_df = pd.DataFrame(res["top_reasons"]).sort_values("shap")
    fig = px.bar(
        reasons_df,
        x="shap",
        y="feature",
        color="direction",
        orientation="h",
        title="Key Risk Drivers (SHAP Impact)",
        labels={"shap": "SHAP Value (Log-Odds Impact)", "feature": ""},
        color_discrete_map=SHAP_COLOR_MAP,
    )
    fig.update_layout(legend_title_text="Risk Direction")
    st.plotly_chart(style_fig(fig), use_container_width=True)

with right:
    st.subheader("Applicant Snapshot")
    r0 = row.iloc[0]
    profile_df = pd.DataFrame(
        [
            ("Loan Duration", f"{int(r0['duration_months'])} months"),
            ("Monthly Payment", f"{float(r0['monthly_payment']):,.0f} CZK"),
            ("Client Age", f"{int(r0['client_age'])} years"),
            ("Account Age", f"{int(r0['account_age_days']):,} days"),
            ("Avg Balance (6m)", f"{float(r0['avg_balance_6m']):,.0f} CZK" if pd.notna(r0["avg_balance_6m"]) else "N/A"),
            ("Payment-to-Income", f"{float(r0['payment_to_income']):.1%}" if pd.notna(r0["payment_to_income"]) else "N/A"),
            ("District Avg Salary", f"{float(r0['avg_salary']):,.0f} CZK"),
        ],
        columns=["Attribute", "Value"],
    )
    st.dataframe(profile_df, use_container_width=True, hide_index=True)