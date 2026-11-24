import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

from app.services.data_service import get_olap_dashboard_url, query_gold
from app.ui_theme import COLORS, apply_theme, style_fig

apply_theme("Executive Dashboard")

st.title("Executive Portfolio Dashboard")
st.caption("Strategic overview of retail loan exposure, default rates, and regional credit performance.")

tab_overview, tab_olap = st.tabs(["Portfolio Overview", "OLAP Explorer"])

with tab_overview:
    df = query_gold("""
        select
            d.region,
            d.district_name as district,
            cast(l.loan_date_key / 10000 as int) as loan_year,
            count(*) as n_loans,
            sum(l.amount) as total_exposure,
            sum(l.default_label) as n_defaults
        from fact_loan l
        join dim_district d on d.district_sk = l.district_sk
        group by 1, 2, 3
    """)

    f1, f2 = st.columns([2, 1])
    regions = sorted(df["region"].dropna().unique().tolist())
    years = sorted(df["loan_year"].dropna().unique().tolist())

    selected_regions = f1.multiselect("Filter by Region", regions, default=regions)
    selected_years = f2.select_slider(
        "Origination Year Range",
        options=years,
        value=(min(years), max(years)),
    )

    fdf = df[
        (df["region"].isin(selected_regions))
        & (df["loan_year"].between(selected_years[0], selected_years[1]))
    ]

    if fdf.empty:
        st.warning("No loan records match the selected filters.")
    else:
        total_loans = int(fdf["n_loans"].sum())
        total_exposure = float(fdf["total_exposure"].sum())
        total_defaults = int(fdf["n_defaults"].sum())
        default_rate = total_defaults / total_loans if total_loans else 0.0

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Loans", f"{total_loans:,}")
        c2.metric("Total Exposure", f"{total_exposure / 1e6:,.2f}M CZK")
        c3.metric("Defaulted Loans", f"{total_defaults:,}")
        c4.metric("Portfolio Default Rate", f"{default_rate:.2%}")

        st.divider()

        left, right = st.columns([1.4, 1])

        with left:
            dist_df = (
                fdf.groupby(["region", "district"], as_index=False)
                .agg(
                    n_loans=("n_loans", "sum"),
                    n_defaults=("n_defaults", "sum"),
                    total_exposure=("total_exposure", "sum"),
                )
            )
            dist_df["default_rate"] = dist_df["n_defaults"] / dist_df["n_loans"]
            top_dist = dist_df.sort_values("default_rate", ascending=False).head(12)

            fig_bar = px.bar(
                top_dist,
                x="default_rate",
                y="district",
                color="region",
                orientation="h",
                title="Top 12 Districts by Default Rate",
                labels={"default_rate": "Default Rate", "district": ""},
            )
            fig_bar.update_layout(
                yaxis={"categoryorder": "total ascending"},
                xaxis_tickformat=".0%",
                legend_title_text="Region",
            )
            st.plotly_chart(style_fig(fig_bar), use_container_width=True)

        with right:
            year_df = (
                fdf.groupby("loan_year", as_index=False)
                .agg(
                    n_loans=("n_loans", "sum"),
                    n_defaults=("n_defaults", "sum"),
                    total_exposure=("total_exposure", "sum"),
                )
            )

            fig_trend = px.bar(
                year_df,
                x="loan_year",
                y="total_exposure",
                title="Annual Loan Exposure (CZK)",
                labels={"loan_year": "Year", "total_exposure": "Exposure"},
                color_discrete_sequence=[COLORS["primary"]],
            )
            st.plotly_chart(style_fig(fig_trend), use_container_width=True)

with tab_olap:
    olap_url = get_olap_dashboard_url()
    if olap_url:
        components.iframe(olap_url, height=820, scrolling=True)
    else:
        st.info("Interactive OLAP workspace is not connected yet. Configure the dashboard URL to enable live exploration.")