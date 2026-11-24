"""Executive Dashboard — Head of Retail Banking (strategic, quarterly).

Answers business question Q1: default rate and exposure by district, period, loan size/term and client profile.
"""
import html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from app import geo, ui
from app.data import AGE_GROUPS, GRADES, data_as_of, loans, policy_threshold

MIN_LOANS_FOR_RATE = 5  # districts with fewer loans show no default rate on the map (too noisy)

ALL_YEARS, ALL_DISTRICTS, ALL_TERMS, ALL_CLIENTS = "All years", "All districts", "All terms", "All clients"
SEGMENTS = {ALL_CLIENTS: None, **{f"Age {g}": ("age_group", g) for g in AGE_GROUPS},
            "Women": ("gender", "F"), "Men": ("gender", "M")}

df_all = loans()
thr = policy_threshold()
as_of = data_as_of()


@st.cache_data(show_spinner=False)
def geojson():
    return geo.load()


key_to_name = {geo.district_key(n): n for n in df_all["district_name"].unique()}

# ---- a click on the map sets the district filter (applied before the widget is drawn) -------------
pick = st.session_state.get("dist_map")
points = pick.selection.points if pick and pick.selection else []
if points:
    loc = points[0].get("location") or (points[0].get("customdata") or [None])[0]
    if loc in key_to_name and loc != st.session_state.get("_map_pick"):
        st.session_state["f_district"] = key_to_name[loc]
        st.session_state["_map_pick"] = loc
elif st.session_state.get("_map_pick"):
    st.session_state["_map_pick"] = None

# ---- header and filters ----------------------------------------------------------------------------
years = sorted(df_all["year"].unique())
with st.container(key="hero_dash"):
    title_slot = st.empty()
    f_year, f_dist, f_term, f_seg = st.columns([0.8, 1.2, 1, 1])
    year = f_year.selectbox("Year", [ALL_YEARS, *reversed(years)], key="f_year")
    district = f_dist.selectbox("District", [ALL_DISTRICTS, *sorted(df_all["district_name"].unique())], key="f_district")
    term = f_term.selectbox("Product (loan term)",
                            [ALL_TERMS, *[f"{m} months" for m in sorted(df_all["duration_months"].unique())]], key="f_term")
    segment = f_seg.selectbox("Client segment", list(SEGMENTS), key="f_segment")
    period = f"loans granted in {year}" if year != ALL_YEARS else f"loans granted {years[0]} to {years[-1]}"
    title_slot.html(ui.hero_title(["Strategic", "Head of Retail Banking"], "Executive Dashboard",
                                  f"Retail credit portfolio, {period}. Loan outcomes as of {as_of:%d %b %Y}."))
st.write("")

# scope = every filter except year (used for trends) ; f = all filters
scope = df_all
if term != ALL_TERMS:
    scope = scope[scope["duration_months"] == int(term.split()[0])]
if SEGMENTS[segment]:
    col, val = SEGMENTS[segment]
    scope = scope[scope[col] == val]
map_scope = scope if year == ALL_YEARS else scope[scope["year"] == year]  # map ignores the district filter
if district != ALL_DISTRICTS:
    scope = scope[scope["district_name"] == district]
f = scope if year == ALL_YEARS else scope[scope["year"] == year]

if f.empty:
    st.info("No loans match these filters. Widen the year, term or client segment.")
    st.stop()

# ---- KPI row ---------------------------------------------------------------------------------------
by_year = (scope.assign(approved=scope["pd"] < thr)
           .groupby("year").agg(n=("loan_id", "size"), amount=("amount", "sum"),
                                dr=("default_label", "mean"), ar=("approved", "mean"))
           .reindex(years))
hi = years.index(year) if year != ALL_YEARS else None
prev = by_year.loc[year - 1] if year != ALL_YEARS and year - 1 in by_year.index else None
since = f"vs {year - 1}" if prev is not None else ""

n, amount, dr = len(f), f["amount"].sum(), f["default_label"].mean()
approved = f[f["pd"] < thr]
ar = len(approved) / n
approved_dr = approved["default_label"].mean() if len(approved) else float("nan")


def delta(cur, old, pct_points=False, fmt="{:+,.0f}"):
    if old is None or pd.isna(old):
        return ""
    return f"{(cur - old) * 100:+.1f} pp" if pct_points else fmt.format(cur - old)


k1, k2, k3, k4 = st.columns(4)
k1.html(ui.kpi("Total loans", f"{n:,}", since or "1993 to 1998, all statuses",
               delta(n, prev["n"] if prev is not None else None),
               spark=ui.sparkline(by_year["n"], highlight=hi), icon_name="files"))
k2.html(ui.kpi("Amount disbursed", ui.fmt_czk(amount), f"avg loan {ui.fmt_czk(f['amount'].mean())}",
               spark=ui.sparkline(by_year["amount"], highlight=hi), icon_name="banknote"))
dr_delta = delta(dr, prev["dr"], True) if prev is not None else ""
k3.html(ui.kpi("Default rate", f"{dr:.1%}", f"{int(f['default_label'].sum())} unpaid (B) or in arrears (D)",
               dr_delta, delta_good=None if not dr_delta else dr < prev["dr"],
               spark=ui.sparkline(by_year["dr"], color=ui.BAD, highlight=hi), icon_name="alert",
               accent=ui.BAD))
k4.html(ui.kpi("Policy approval rate", f"{ar:.1%}",
               f"PD < {thr:.2f}, accepted default {approved_dr:.1%}" if len(approved) else f"PD < {thr:.2f}",
               spark=ui.sparkline(by_year["ar"], color=ui.GOOD, highlight=hi), icon_name="shield_check", accent=ui.GOOD))

st.write("")

# ---- map + trend -----------------------------------------------------------------------------------
left, right = st.columns([1.15, 1], gap="medium")

with left.container(key="card_map"):
    ui.card_header("Default rate by district", "Branch district of the loan account. Click a district to filter.", "map")
    metric = st.segmented_control("Colour by", ["Default rate", "Loans", "Amount"], default="Default rate",
                                  key="map_metric", label_visibility="collapsed") or "Default rate"

    d = (map_scope.groupby(["district_name", "region"])
         .agg(n=("loan_id", "size"), defaults=("default_label", "sum"), amount=("amount", "sum"))
         .reset_index())
    d["rate"] = d["defaults"] / d["n"]
    d["key"] = d["district_name"].map(geo.district_key)
    gj = geojson()
    all_keys = [ft["id"] for ft in gj["features"]]
    names = {ft["id"]: ft["properties"]["name"] for ft in gj["features"]}

    shown = d if metric != "Default rate" else d[d["n"] >= MIN_LOANS_FOR_RATE]
    zcol, zfmt = {"Default rate": ("rate", ".0%"), "Loans": ("n", ",d"), "Amount": ("amount", ",.0f")}[metric]
    # cap the scale at the 95th percentile so one small outlier district does not wash out the rest
    zmax = float(shown[zcol].quantile(0.95)) if len(shown) > 3 else float(shown[zcol].max() or 1)
    hover = ("<b>%{customdata[1]}</b>, %{customdata[2]}<br>Loans: %{customdata[3]:,}<br>"
             "Default rate: %{customdata[4]:.1%} (%{customdata[5]} defaults)<br>"
             "Amount: CZK %{customdata[6]:,.0f}<extra></extra>")

    fig = go.Figure()
    sparse = d.set_index("key")
    fig.add_trace(go.Choropleth(  # base layer: every district, grey = no loans / too few loans to rate
        geojson=gj, locations=all_keys, z=[0] * len(all_keys),
        colorscale=[[0, "#E4E8EF"], [1, "#E4E8EF"]], showscale=False,
        marker_line_color="#FFFFFF", marker_line_width=0.6,
        customdata=[[k, names[k], sparse.loc[k, "n"] if k in sparse.index else 0] for k in all_keys],
        hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[2]} loans — too few to rate<extra></extra>",
    ))
    fig.add_trace(go.Choropleth(
        geojson=gj, locations=shown["key"].tolist(), z=shown[zcol].tolist(),
        colorscale=[[i / (len(ui.BLUES) - 1), c] for i, c in enumerate(ui.BLUES)],
        marker_line_color="#FFFFFF", marker_line_width=0.6,
        customdata=shown[["key", "district_name", "region", "n", "rate", "defaults", "amount"]].to_numpy(dtype=object),
        hovertemplate=hover,
        zmin=0, zmax=zmax,
        colorbar=dict(thickness=10, len=0.8, x=0.95, outlinewidth=0, tickformat=zfmt, tickfont=dict(size=13),
                      title=dict(text="", side="right")),
    ))
    if district != ALL_DISTRICTS:  # outline the selected district
        k = geo.district_key(district)
        fig.add_trace(go.Choropleth(
            geojson=gj, locations=[k], z=[0], colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
            showscale=False, marker_line_color=ui.INK, marker_line_width=2.2, hoverinfo="skip"))
    fig.update_geos(visible=False, projection_type="mercator", bgcolor="rgba(0,0,0,0)",
                    lonaxis_range=[12.05, 18.9], lataxis_range=[48.55, 51.07], domain=dict(x=[0, 0.93], y=[0, 1]))
    ui.plotly_base(fig, 380)
    fig.update_layout(dragmode=False, clickmode="event+select")
    st.plotly_chart(fig, key="dist_map", on_select="rerun", selection_mode="points",
                    config={"displayModeBar": False, "scrollZoom": False}, width="stretch")
    if metric == "Default rate":
        st.caption(f"Grey: fewer than {MIN_LOANS_FOR_RATE} loans in the selection, rate not shown.")

with right.container(key="card_trend"):
    monthly = year != ALL_YEARS
    ui.card_header("Default rate and amount over time",
                   f"Loans granted in {year}, by month" if monthly else "By the date the loan was granted", "trend")
    if monthly:
        grain = "month"
        st.segmented_control("Grain", ["Month"], default="Month", key="trend_grain_m", disabled=True,
                             label_visibility="collapsed")  # keeps the card layout identical to the map card
    else:
        grain = {"Year": "year_start", "Quarter": "quarter"}[
            st.segmented_control("Grain", ["Year", "Quarter"], default="Year", key="trend_grain",
                                 label_visibility="collapsed") or "Year"]
    src = (scope if not monthly else scope[scope["year"] == year]).assign(
        year_start=lambda x: pd.to_datetime(x["year"].astype(str) + "-01-01"))
    tr = src.groupby(grain).agg(n=("loan_id", "size"), dr=("default_label", "mean"), amount=("amount", "sum"))
    full = {"year_start": pd.to_datetime([f"{y}-01-01" for y in years]),
            "month": pd.date_range(f"{year}-01-01", periods=12, freq="MS") if monthly else None}.get(grain)
    if full is not None:  # keep empty periods visible as gaps instead of silently dropping them
        tr = tr.reindex(full).fillna({"n": 0, "amount": 0})
    tr = tr.rename_axis(grain).reset_index()
    tr["lbl"] = {"month": tr[grain].dt.strftime("%b %Y"), "year_start": tr[grain].dt.year.astype(str),
                 "quarter": tr[grain].dt.year.astype(str) + " Q" + tr[grain].dt.quarter.astype(str)}[grain]
    x = tr["lbl"].tolist()  # categorical axis; plain list (Plotly mis-serialises pandas 3 string arrays)

    tf = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.58, 0.42], vertical_spacing=0.12,
                       subplot_titles=("Default rate", "Amount disbursed (CZK M)"))
    tf.add_trace(go.Scatter(x=x, y=tr["dr"], mode="lines+markers", line=dict(color=ui.BLUE, width=2.5, shape="spline", smoothing=0.6),
                            fill="tozeroy", fillcolor="rgba(41,82,227,0.08)",
                            marker=dict(size=8, color=ui.BLUE, line=dict(color="#fff", width=1.5)),
                            customdata=tr[["lbl", "n"]].to_numpy(dtype=object),
                            hovertemplate="%{customdata[0]}<br>Default rate %{y:.1%}<br>%{customdata[1]} loans<extra></extra>"),
                 row=1, col=1)
    tf.add_trace(go.Bar(x=x, y=tr["amount"] / 1e6, marker=dict(color=ui.BLUE_SOFT, cornerradius=3),
                        customdata=tr[["lbl", "n"]].to_numpy(dtype=object),
                        hovertemplate="%{customdata[0]}<br>CZK %{y:,.1f}M<br>%{customdata[1]} loans<extra></extra>"),
                 row=2, col=1)
    recent = [i for i, lbl in enumerate(x) if lbl.startswith("1998")]
    if not monthly and recent:  # right-censoring: recent loans have not had time to default
        # numeric positions: on a category axis a label like "1998" would be read as index 1998
        tf.add_vrect(x0=recent[0] - 0.5, x1=recent[-1] + 0.5, fillcolor="#8A94A8", opacity=0.10, line_width=0,
                     row="all", col=1)
        tf.add_annotation(x=1, y=1.0, xref="paper", yref="y domain", xanchor="right", yanchor="bottom",
                          showarrow=False, text="Shaded: 1998, too recent to judge defaults",
                          font=dict(size=12, color=ui.INK_3))
    ui.plotly_base(tf, 440)
    tf.update_yaxes(gridcolor=ui.LINE, zeroline=False, tickfont=dict(size=13))
    tf.update_yaxes(tickformat=".0%", rangemode="tozero", row=1, col=1)
    tf.update_xaxes(showgrid=False, tickfont=dict(size=13), type="category",
                    nticks=8 if grain == "quarter" else None)
    tf.update_layout(bargap=0.25, margin=dict(l=8, r=8, t=24, b=8))
    for a in tf.layout.annotations[:2]:
        a.update(font=dict(size=14, color=ui.INK_2), x=0, xanchor="left")
    st.plotly_chart(tf, config={"displayModeBar": False}, width="stretch", key="trend")

st.write("")

# ---- drill-down table: region -> district -> loan ---------------------------------------------------
TABLE_CSS = f"""
<style>
.dd {{ font-size: 0.98rem; color: {ui.INK}; font-variant-numeric: tabular-nums; }}
.dd .row {{ display: grid; grid-template-columns: 2.3fr 0.7fr 1fr 1fr 1.1fr 0.8fr 1.5fr; align-items: center;
           gap: 8px; padding: 7px 10px; border-bottom: 1px solid {ui.LINE}; }}
.dd .hdr {{ color: {ui.INK_2}; font-weight: 600; background: #F6F8FB; border-radius: 8px 8px 0 0; }}
.dd .num {{ text-align: right; }}
.dd summary {{ list-style: none; cursor: pointer; }}
.dd summary::-webkit-details-marker {{ display: none; }}
.dd summary .name::before {{ content: "›"; display: inline-block; width: 14px; color: {ui.INK_3};
                            transition: transform .15s; font-weight: 700; }}
.dd details[open] > summary .name::before {{ transform: rotate(90deg); }}
.dd summary:hover {{ background: #F3F6FA; }}
.dd .lvl0 {{ font-weight: 650; }}
.dd .lvl1 .name {{ padding-left: 18px; }}
.dd .lvl2 {{ color: {ui.INK_2}; font-size: 0.92rem; }}
.dd .lvl2 .name {{ padding-left: 50px; }}
.dd .mix {{ display: flex; align-items: center; gap: 8px; }}
.dd .bar {{ display: flex; gap: 2px; height: 10px; flex: 1; min-width: 60px; }}
.dd .bar span {{ border-radius: 2px; }}
.dd .mixlbl {{ color: {ui.INK_3}; font-size: 0.86rem; width: 52px; text-align: right; }}
.dd .muted {{ color: {ui.INK_3}; }}
</style>
"""
STATUS_LABEL = {"A": "Paid", "B": "Unpaid", "C": "Running OK", "D": "In arrears"}


def mix_bar(g: pd.Series) -> str:
    share = g.value_counts(normalize=True).reindex(GRADES, fill_value=0)
    segs = "".join(f'<span style="width:{s * 100:.1f}%;background:{ui.GRADE_STYLE[k][1] if k == "E" else ui.GRADE_STYLE[k][0]}"></span>'
                   for k, s in share.items() if s > 0)
    tip = ", ".join(f"{k} {s:.0%}" for k, s in share.items())
    return f'<div class="mix" title="{tip}"><div class="bar">{segs}</div><span class="mixlbl">E {share["E"]:.0%}</span></div>'


def agg_cells(g: pd.DataFrame) -> str:
    return (f'<span class="num">{len(g):,}</span><span class="num">{ui.fmt_czk(g["amount"].sum())}</span>'
            f'<span class="num">{ui.fmt_czk(g["amount"].mean())}</span>'
            f'<span class="num">{g["default_label"].mean():.1%}</span>'
            f'<span class="num">{g["pd"].mean():.2f}</span>{mix_bar(g["grade"])}')


with st.container(key="card_table"):
    t, s1, s2, s3 = st.columns([2.2, 1.2, 1.0, 0.7], vertical_alignment="bottom")
    with t:
        ui.card_header("Portfolio drill-down",
                       "Region, then district, then loan. Bar shows the risk-grade mix, label the share in grade E.", "table")
    query = s1.text_input("Search", placeholder="District or loan ID", label_visibility="collapsed").strip()
    sort = s2.selectbox("Sort", ["Default rate", "Loans", "Amount"], label_visibility="collapsed")
    s3.download_button("CSV", f[["loan_id", "account_id", "region", "district_name", "loan_date", "amount",
                                 "duration_months", "monthly_payment", "status", "default_label", "pd", "grade"]]
                       .to_csv(index=False), file_name="loans_filtered.csv", icon=":material/download:",
                       width="stretch")

    tbl = f
    if query:
        tbl = (tbl[tbl["loan_id"].astype(str) == query] if query.isdigit() else
               tbl[tbl["district_name"].str.contains(query, case=False) | tbl["region"].str.contains(query, case=False)])
    sort_key = {"Default rate": lambda g: g["default_label"].mean(), "Loans": len, "Amount": lambda g: g["amount"].sum()}[sort]
    open_all = bool(query) or district != ALL_DISTRICTS

    rows = ['<div class="row hdr"><span>Region / district / loan</span><span class="num">Loans</span>'
            '<span class="num">Amount</span><span class="num">Avg loan</span><span class="num">Default rate</span>'
            '<span class="num">Avg PD</span><span>Risk grade</span></div>']
    regions = sorted(tbl.groupby("region"), key=lambda kv: sort_key(kv[1]), reverse=True)
    for region, rg in regions:
        dists = sorted(rg.groupby("district_name"), key=lambda kv: sort_key(kv[1]), reverse=True)
        inner = []
        for dname, dg in dists:
            loan_rows = "".join(
                f'<div class="row lvl2"><span class="name">Loan {r.loan_id}, {r.loan_date:%d %b %Y}, '
                f'{r.duration_months} months</span><span class="num muted">1</span>'
                f'<span class="num">{ui.fmt_czk(r.amount)}</span><span class="num muted">—</span>'
                f'<span class="num">{STATUS_LABEL[r.status]}</span><span class="num">{r.pd:.2f}</span>'
                f'<span>{ui.grade_badge(r.grade)}</span></div>'
                for r in dg.sort_values("pd", ascending=False).itertuples())
            inner.append(f'<details{" open" if open_all else ""}><summary class="row lvl1">'
                         f'<span class="name">{html.escape(dname)}</span>{agg_cells(dg)}</summary>{loan_rows}</details>')
        rows.append(f'<details{" open" if open_all or len(regions) == 1 else ""}><summary class="row lvl0">'
                    f'<span class="name">{html.escape(region)}</span>{agg_cells(rg)}</summary>{"".join(inner)}</details>')

    if len(rows) == 1:
        st.caption("No region, district or loan matches the search.")
    else:
        st.html(TABLE_CSS + f'<div class="dd">{"".join(rows)}</div>')
