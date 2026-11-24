import plotly.express as px
import streamlit as st

from app.services.data_service import get_threshold_loans
from app.ui_theme import COLORS, apply_theme, style_fig
from ml.threshold import LGD, MARGIN, MAX_DEFAULT_RATE, optimise

apply_theme("Policy What-if Simulator")

st.title("Policy What-if Simulator")
st.caption("Simulate approval thresholds to balance lending volume, default risk, and expected portfolio profit.")

loans = get_threshold_loans()

with st.container(border=True):
    st.subheader("Economic & Risk Assumptions")
    p1, p2, p3 = st.columns(3)
    lgd = p1.slider("Loss Given Default (LGD)", 0.10, 1.00, float(LGD), 0.05)
    margin = p2.slider("Annual Interest Margin", 0.01, 0.25, float(MARGIN), 0.01)
    max_dr = p3.slider("Max Default Rate Cap", 0.02, 0.20, float(MAX_DEFAULT_RATE), 0.01)

res = optimise(loans, lgd=lgd, margin=margin, max_default_rate=max_dr)
best = res["profit_max"]
sweep_df = res["sweep"]
baseline_profit = res["approve_all_profit"]
profit_uplift = best["profit"] - baseline_profit

m1, m2, m3, m4 = st.columns(4)
m1.metric("Optimal PD Threshold", f"{best['threshold']:.2%}")
m2.metric("Approval Rate", f"{best['approval_rate']:.1%}", f"{int(best['n_approved'])} loans")
m3.metric("Expected Default Rate", f"{best['default_rate']:.2%}")
m4.metric("Expected Profit", f"{best['profit'] / 1e6:,.2f}M CZK", f"{profit_uplift / 1e6:+,.2f}M vs Approve-All")

col_btn, col_note = st.columns([1.2, 2.8])
with col_btn:
    if st.button("Apply Optimal Threshold to Loan Assistant", type="primary", use_container_width=True):
        st.session_state["active_threshold"] = float(best["threshold"])
        st.success(f"System threshold updated to {best['threshold']:.2%}")
with col_note:
    if res["constrained"] is not None:
        c = res["constrained"]
        st.info(
            f"Under the **{max_dr:.0%} default cap**, max approval rate is **{c['approval_rate']:.1%}** "
            f"at threshold **{c['threshold']:.2%}** (Profit: {c['profit'] / 1e6:,.2f}M CZK)."
        )
    else:
        st.warning(f"No threshold satisfies the {max_dr:.0%} default rate cap.")

st.divider()

left, right = st.columns(2)

with left:
    fig_profit = px.line(
        sweep_df,
        x="threshold",
        y="profit",
        title="Expected Profit vs. PD Threshold",
        labels={"threshold": "PD Approval Threshold", "profit": "Expected Profit (CZK)"},
        color_discrete_sequence=[COLORS["primary"]],
    )
    fig_profit.add_vline(
        x=best["threshold"],
        line_dash="dash",
        line_color=COLORS["danger"],
        annotation_text=f"Optimal: {best['threshold']:.2f}",
    )
    st.plotly_chart(style_fig(fig_profit), use_container_width=True)

with right:
    fig_tradeoff = px.line(
        sweep_df,
        x="approval_rate",
        y="default_rate",
        title="Approval Rate vs. Default Rate Trade-off",
        labels={"approval_rate": "Approval Rate", "default_rate": "Default Rate"},
        color_discrete_sequence=[COLORS["accent"]],
    )
    fig_tradeoff.add_hline(
        y=max_dr,
        line_dash="dash",
        line_color=COLORS["warning"],
        annotation_text=f"Cap: {max_dr:.0%}",
    )
    fig_tradeoff.update_layout(xaxis_tickformat=".0%", yaxis_tickformat=".0%")
    st.plotly_chart(style_fig(fig_tradeoff), use_container_width=True)