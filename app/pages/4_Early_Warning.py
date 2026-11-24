import plotly.express as px
import streamlit as st

from app.services.data_service import get_early_warning
from app.ui_theme import ALERT_BADGES, ALERT_COLOR_MAP, apply_theme, style_fig

apply_theme("Early Warning Monitor")

st.title("Early Warning Monitor")
st.caption("Proactive risk monitoring of running loans to detect early signs of arrears.")

ew = get_early_warning().copy()

n_total = len(ew)
n_red = int((ew["light"] == "red").sum())
n_amber = int((ew["light"] == "amber").sum())
n_arrears = int(ew["in_arrears"].sum())

c1, c2, c3, c4 = st.columns(4)
c1.metric("Running Loans", f"{n_total:,}")
c2.metric("Red Alert (Top 10%)", f"{n_red:,}")
c3.metric("Amber Alert (Next 15%)", f"{n_amber:,}")
c4.metric("Currently in Arrears", f"{n_arrears:,}", f"{n_arrears / n_total:.1%}")

st.divider()

f1, f2 = st.columns([2, 1])
lights = f1.multiselect("Alert Level", ["red", "amber", "green"], default=["red", "amber"])
min_score = f2.slider("Minimum EW Risk Score", 0.0, 1.0, 0.0, 0.05)

filtered = ew[(ew["light"].isin(lights)) & (ew["ew_score"] >= min_score)].copy()
filtered["status_badge"] = filtered["light"].map(ALERT_BADGES)

left, right = st.columns([2.2, 1])

with left:
    st.subheader(f"Watchlist ({len(filtered)} loans)")
    st.dataframe(
        filtered[["loan_id", "status_badge", "ew_score", "top_reason", "monthly_payment", "last_balance", "in_arrears"]],
        use_container_width=True,
        hide_index=True,
        column_config={
            "loan_id": st.column_config.NumberColumn("Loan ID", format="%d"),
            "status_badge": st.column_config.TextColumn("Alert"),
            "ew_score": st.column_config.ProgressColumn("EW Score", min_value=0.0, max_value=1.0, format="%.2f"),
            "top_reason": st.column_config.TextColumn("Primary Risk Driver", width="large"),
            "monthly_payment": st.column_config.NumberColumn("Monthly Payment", format="%,.0f CZK"),
            "last_balance": st.column_config.NumberColumn("Last Balance", format="%,.0f CZK"),
            "in_arrears": st.column_config.CheckboxColumn("In Arrears"),
        },
    )
    st.download_button(
        "Export Watchlist (CSV)",
        filtered.drop(columns=["status_badge"]).to_csv(index=False),
        "ew_watchlist.csv",
        "text/csv",
        type="primary",
    )

with right:
    st.subheader("Alert Distribution")
    counts = ew["light"].value_counts().reset_index()
    counts.columns = ["light", "count"]
    fig = px.pie(
        counts,
        names="light",
        values="count",
        hole=0.55,
        color="light",
        color_discrete_map=ALERT_COLOR_MAP,
    )
    st.plotly_chart(style_fig(fig, height=360), use_container_width=True)