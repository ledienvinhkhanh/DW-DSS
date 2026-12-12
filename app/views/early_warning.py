"""Early Warning Monitor: Head of Credit Risk Management (tactical, monthly).

Answers business question Q5: which running loans show early signs of deterioration and need action (goal G6).
Loans already in arrears are a collections case, so the list only holds loans still paying on time that carry a
warning. Work is split by level: High (red light) goes to the Head of Credit Risk, Medium (amber) to the branch.
"""
import html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import monitor, ui
from app.data import GRADES, data_as_of

LIGHT_STYLE = {"red": ("#F8D3D3", "#8E1F1F", "High"), "amber": ("#FDF0CF", "#7A4E00", "Medium"),
               "green": ("#DDF3E4", "#155E33", "Low")}
OWNER = {"red": "Credit Risk", "amber": "Branch", "green": "None"}  # who works the loan at each level
LEVELS = {"All flagged": ["red", "amber"], "High (red)": ["red"], "Medium (amber)": ["amber"]}

as_of = data_as_of()
w_all = monitor.watchlist()
red_cut, amber_cut = monitor.lights()

# ---- header and filters ---------------------------------------------------------------------------------
with st.container(key="hero_ew"):
    st.html(ui.hero_title(["Tactical", "Head of Credit Risk Management"], "Early Warning Monitor",
                          f"Running loans as of {as_of:%d %b %Y}, ranked by early-warning score."))
    f1, f2, f3 = st.columns([1.3, 1.1, 0.8], vertical_alignment="bottom")
    district = f1.selectbox("District", ["All districts", *sorted(w_all["district_name"].unique())], key="ew_district")
    level = f2.selectbox("Warning level", list(LEVELS), key="ew_level",
                         help="High (red light) is handled by the Head of Credit Risk, Medium (amber) by the branch.")
    grade = f3.selectbox("Grade at start", ["All", *GRADES], key="ew_grade")
st.write("")

w = w_all[w_all["light"].isin(LEVELS[level]) & (w_all["status"] == "On time")]  # arrears = collections
if district != "All districts":
    w = w[w["district_name"] == district]
if grade != "All":
    w = w[w["grade"] == grade]

# ---- KPI tiles -------------------------------------------------------------------------------------------
on_time = w_all[w_all["status"] == "On time"]
flagged = on_time[on_time["light"] != "green"]
red = w_all[w_all["light"] == "red"]


def tile(label, value, note, icon_name, accent=ui.BLUE):
    return (f'<div class="kpi" style="min-height:0"><div class="kpi-head">{ui.icon_chip(icon_name, accent, size=18)}'
            f'<div class="kpi-label">{label}</div></div>'
            f'<div class="kpi-mid"><span class="kpi-value">{value}</span></div><div class="kpi-note">{note}</div></div>')


k1, k2, k3, k4 = st.columns(4)
k1.html(tile("Running loans", f"{len(w_all)}",
             f"{len(on_time)} on time, {len(w_all) - len(on_time)} in arrears", "clock"))
k2.html(tile("Flagged, still on time", f"{len(flagged)}",
             f"{(flagged['light'] == 'red').sum()} high, {(flagged['light'] == 'amber').sum()} medium",
             "flag", ui.BAD))
k3.html(tile("Left to repay, flagged", f"CZK {flagged['remaining_exposure'].sum() / 1e6:,.2f}M",
             f"{flagged['remaining_exposure'].sum() / on_time['remaining_exposure'].sum():.0%} of on-time loans", "banknote"))
k4.html(tile("High-level hit rate", f"{red['in_arrears'].mean():.0%}",
             f"{int(red['in_arrears'].sum())} of {len(red)} already in arrears", "crosshair", ui.GOOD))

st.write("")

# ---- watchlist + detail ----------------------------------------------------------------------------------
c_list, c_det = st.columns([2.05, 1], gap="medium")

with c_list.container(key="card_watch"):
    t1, t2 = st.columns([3, 1], vertical_alignment="bottom")
    with t1:
        ui.card_title("Watchlist", "bell",
                      f"{len(w)} loans. Click a row to see why it is flagged.")
    table = pd.DataFrame({
        "Loan": w["loan_id"], "District": w["district_name"],
        "Level": [f"{LIGHT_STYLE[l][2]} {v:.2f}" for l, v in zip(w["light"], w["ew_score"])],
        "Handled by": w["light"].map(OWNER),
        "Left to pay": w["remaining_exposure"], "Main reason": w["main_reason"],
    }).reset_index(drop=True)
    t2.download_button("Export CSV", table.to_csv(index=False), file_name=f"watchlist_{as_of:%Y%m%d}.csv",
                       icon=":material/download:", width="stretch", disabled=table.empty)

    def light_css(v):
        style = next((st_ for st_ in LIGHT_STYLE.values() if v.startswith(st_[2])), None)
        return f"background-color:{style[0]};color:{style[1]};font-weight:600" if style else ""

    if table.empty:
        st.info("No loans match these filters.")
        sel_id = None
    else:
        event = st.dataframe(
            table.style.map(light_css, subset=["Level"]), key="ew_table", on_select="rerun",
            selection_mode="single-row", hide_index=True, height=700, width="stretch",
            column_config={
                "Loan": st.column_config.NumberColumn(format="%d", width=64),
                "District": st.column_config.TextColumn(width=125),
                "Level": st.column_config.TextColumn(width=110, help=f"Warning level and early-warning score. High "
                                                     f"(red) from {red_cut:.2f}, medium (amber) from {amber_cut:.2f}"),
                "Handled by": st.column_config.TextColumn(width=100),
                "Left to pay": st.column_config.NumberColumn("Left (CZK)", format="%,.0f", width=90),
                "Main reason": st.column_config.TextColumn(width="large"),
            })
        rows = event.selection.rows if event and event.selection else []
        sel_id = int(table.loc[rows[0] if rows else 0, "Loan"])

with c_det.container(key="card_detail"):
    if sel_id is None:
        ui.card_title("Why flagged", "shield", "Select a loan in the watchlist")
    else:
        r = w_all.set_index("loan_id").loc[sel_id]
        bg, fg, word = LIGHT_STYLE[r.light]
        ui.card_title(f"Loan {sel_id}", "shield", f"{r.district_name}, granted {r.loan_date:%b %Y}, handled by {OWNER[r.light]}")
        st.html(
            f'<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px">'
            + "".join(f'<div style="background:{b};border-radius:10px;padding:8px 12px">'
                      f'<div style="font-size:1.2rem;font-weight:800;color:{c};white-space:nowrap">{v}</div>'
                      f'<div style="font-size:0.8rem;color:{ui.INK_2};white-space:nowrap">{lbl}</div></div>'
                      for v, lbl, b, c in [(f"{r.ew_score:.2f}", f"{word} level", bg, fg),
                                           (f"{r.remaining_exposure / 1e3:,.0f}K", "CZK left", "#F3F6FA", ui.INK),
                                           (f"{int(r.remaining_months)}/{int(r.duration_months)}", "months left", "#F3F6FA", ui.INK)])
            + "</div>")

        reasons = monitor.factor_shap()
        rs = reasons[reasons["loan_id"] == sel_id]
        rs = rs.reindex(rs["shap"].abs().sort_values(ascending=False).index).head(5)[::-1]
        mx = float(rs["shap"].abs().max()) or 1.0
        bars = "".join(
            f'<div style="display:grid;grid-template-columns:1fr 34%;gap:10px;align-items:center;margin:0 0 9px 0">'
            f'<div><div style="color:{ui.INK};font-size:0.95rem">{html.escape(x.label)}</div>'
            f'<div style="color:{ui.INK_3};font-size:0.82rem">{html.escape(x.value_text)}</div></div>'
            f'<div style="display:flex;align-items:center;gap:8px"><div style="flex:1;height:10px;background:#F1F4F9;'
            f'border-radius:5px"><div style="width:{abs(x.shap) / mx * 100:.0f}%;height:100%;border-radius:5px;'
            f'background:{ui.RISK_UP if x.shap > 0 else ui.RISK_DOWN}"></div></div>'
            f'<span style="font-size:0.85rem;color:{ui.INK_2};width:42px;text-align:right">{x.shap:+.2f}</span></div></div>'
            for x in rs[::-1].itertuples())
        st.html(f'<p class="card-sub" style="margin:16px 0 8px 0;font-weight:600;letter-spacing:0.04em">MAIN REASONS '
                f'<span style="font-weight:400;letter-spacing:0">(red raises the risk, blue lowers it)</span></p>{bars}')

        bal = monitor.balance_history(int(r.account_id), f"{as_of:%Y-%m-%d}")
        st.html(f'<p class="card-sub" style="margin:4px 0 0 0;font-weight:600;letter-spacing:0.04em">'
                'MONTH-END BALANCE, LAST 12 MONTHS</p>')
        if not bal.empty:
            bal["month"] = pd.to_datetime(bal["month"])
            b = go.Figure(go.Scatter(x=bal["month"], y=bal["closing_balance"], mode="lines+markers",
                                     line=dict(color=ui.BLUE, width=2), marker=dict(size=7, color=ui.BLUE),
                                     hovertemplate="%{x|%b %Y}: CZK %{y:,.0f}<extra></extra>"))
            b.add_hline(y=r.monthly_payment, line=dict(color=ui.INK_3, dash="dot", width=1),
                        annotation_text=f"instalment CZK {r.monthly_payment:,.0f}", annotation_position="top left",
                        annotation_font=dict(size=11, color=ui.INK_3))
            b.add_hline(y=0, line=dict(color=ui.BAD, width=1))
            ui.plotly_base(b, 170)
            b.update_xaxes(showgrid=False, tickformat="%b", tickfont=dict(size=11))
            b.update_yaxes(gridcolor=ui.LINE, tickfont=dict(size=11), tickformat="~s")
            b.update_layout(margin=dict(l=4, r=4, t=4, b=4))
            st.plotly_chart(b, config={"displayModeBar": False}, width="stretch", key="ew_balance")

        if r.light == "red":
            action = (f"Credit Risk: contact the client before the next instalment of CZK {r.monthly_payment:,.0f} "
                      "and check whether income has dropped; consider restructuring.")
        elif r.light == "amber":
            action = ("Branch: check the client's income and balance with them, then review the loan again at "
                      "the next monthly run.")
        else:
            action = "No action needed."
        st.html(f'<div style="background:{bg};color:{fg};border-radius:10px;padding:10px 14px;margin-top:6px">'
                f'<b>Suggested action:</b> {html.escape(action)}</div>')
