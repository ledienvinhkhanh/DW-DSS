"""Policy What-if Simulator: Head of Credit Risk Management (tactical, monthly).

Answers business question Q4: which approval cut-off balances lending volume against losses and profit.
Supports G1 (cut defaults by a third), G2 (approval no more than 10% lower) and G4 (one cut-off for all
branches: "Apply to all pages" sets the threshold the Dashboard and the Loan Decision Assistant use).

Simulated on the 682 historical loans with their out-of-fold PDs, using ml.threshold.sweep (Stage 3):
  accepted and repaid : + margin x amount x term / 12
  accepted, defaulted : - LGD x amount
  declined            :   0
Current practice = every historical loan was granted (approval 100%).
"""
import html

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import ui
from app.data import default_threshold, policy_threshold
from ml.threshold import LGD, MARGIN, load_loans, sweep

GRID = np.round(np.arange(0.02, 1.0, 0.01), 2)  # to 0.99 so the curve reaches "accept all"


@st.cache_data(show_spinner=False)
def portfolio() -> pd.DataFrame:
    return load_loans()  # loan_id, default_label, amount, duration_months, pd (out-of-fold)


L = portfolio()
y = L["default_label"].to_numpy()
BASE_DR = y.mean()
DR_TARGET = BASE_DR * 2 / 3   # project goal G1: default rate down by at least one third
APPROVAL_TARGET = 0.90        # project goal G2: approval no more than 10% below today's 100%


def evaluate(t: float, margin: float, lgd: float) -> dict:
    acc = (L["pd"] < t).to_numpy()
    gain = np.where(y == 1, -lgd * L["amount"], margin * L["amount"] * L["duration_months"] / 12)
    n = int(acc.sum())
    return dict(threshold=t, margin=margin, lgd=lgd, accepted=n, approval=n / len(L),
                default_rate=y[acc].mean() if n else np.nan,
                loss=float((lgd * L["amount"])[acc & (y == 1)].sum()), profit=float(gain[acc].sum()),
                defaults_avoided=int(((~acc) & (y == 1)).sum()), good_declined=int(((~acc) & (y == 0)).sum()),
                margin_forgone=float(gain[(~acc) & (y == 0)].sum()),
                loss_avoided=float((lgd * L["amount"])[(~acc) & (y == 1)].sum()))


def goals(r: dict) -> tuple[bool, bool]:
    return bool(r["default_rate"] <= DR_TARGET), bool(r["approval"] >= APPROVAL_TARGET)


# ---- header ---------------------------------------------------------------------------------------------
with st.container(key="hero_policy"):
    st.html(ui.hero_title(["Tactical", "Head of Credit Risk Management"], "Policy What-if Simulator",
                          f"Choose the approval cut-off. Simulated on the {len(L)} historical loans (1993 to 1998) "
                          "with out-of-fold PDs."))
st.write("")
kpi_row = st.container()  # filled after the sliders are read
st.write("")
left, c1, c2 = st.columns([1, 1.3, 1.3], gap="medium")

# ---- parameters -----------------------------------------------------------------------------------------
active = policy_threshold()
with left.container(key="card_params"):
    ui.card_title("Policy parameters", "sliders")
    if st.session_state.pop("_pol_reset", False):
        for k in ("pol_t", "pol_r", "pol_lgd"):
            st.session_state.pop(k, None)
    t = st.slider("Cut-off: accept if PD below", 0.02, 0.80, value=float(round(active, 2)), step=0.01,
                  key="pol_t", format="%.2f")
    margin = st.slider("Interest margin per year", 2, 15, value=round(MARGIN * 100), step=1, key="pol_r",
                       format="%d%%", help="Assumed value, not in the data.") / 100
    lgd = st.slider("Loss given default", 20, 100, value=round(LGD * 100), step=5, key="pol_lgd", format="%d%%",
                    help="Share of the loan amount lost when it defaults. Assumed value.") / 100
    cur = evaluate(t, margin, lgd)
    st.html(f'<div style="background:#F3F6FA;border-radius:10px;padding:10px 12px;font-size:0.95rem;margin:4px 0 12px 0">'
            f'<b>{cur["accepted"]}</b> of {len(L)} loans would be accepted</div>'
            f'<p class="card-sub" style="margin:0 0 4px 0;font-weight:600;letter-spacing:0.04em">POLICY TARGETS</p>'
            f'<p style="margin:0;font-size:0.95rem">Default rate at most <b>{DR_TARGET:.1%}</b> '
            f'(a third below {BASE_DR:.1%})<br>Approval at least <b>{APPROVAL_TARGET:.0%}</b> (at most 10% below 100%)</p>')
    applied = abs(t - active) < 1e-9
    if st.button("Applied to all pages" if applied else f"Apply PD < {t:.2f} to all pages",
                 type="secondary" if applied else "primary",
                 width="stretch", disabled=applied):
        st.session_state["policy_threshold"] = t
        st.rerun()
    b1, b2 = st.columns([1.6, 1])
    if b1.button("Save scenario", width="stretch"):
        st.session_state.setdefault("scenarios", []).append(cur)
    if b2.button("Reset", width="stretch", type="tertiary"):
        st.session_state["_pol_reset"] = True
        st.session_state.pop("policy_threshold", None)
        st.rerun()
    st.caption(f"Active policy: accept if PD < {active:.2f}"
               + (" (Stage 3 default)." if abs(active - default_threshold()) < 1e-9 else "."))

# ---- KPI tiles ------------------------------------------------------------------------------------------
base = evaluate(1.01, margin, lgd)  # approve everything = current practice
g1, g2 = goals(cur)


def tile(label, value, vs, chip=None, icon_name="target", accent=ui.BLUE):
    c = ""
    if chip is not None:
        name, ok = chip
        bg, fg = ui.DECISION_STYLE["approve" if ok else "reject"][:2]
        c = (f'<span style="background:{bg};color:{fg};border-radius:999px;padding:2px 9px;'
             f'font-size:0.78rem;font-weight:700;white-space:nowrap">{"on target" if ok else "off target"}</span>')
    return (f'<div class="kpi" style="min-height:0"><div class="kpi-head">{ui.icon_chip(icon_name, accent, size=18)}'
            f'<div class="kpi-label">{label}</div></div>'
            f'<div class="kpi-mid" style="display:flex;align-items:center;gap:10px;flex-wrap:nowrap">'
            f'<span class="kpi-value">{value}</span>{c}</div><div class="kpi-note">{vs}</div></div>')


def m(x):
    return f"CZK {x / 1e6:,.2f}M"


with kpi_row:
    k1, k2, k3, k4 = st.columns(4)
    k1.html(tile("Approval rate", f"{cur['approval']:.1%}", f"{(cur['approval'] - 1) * 100:+.1f} pp vs 100% today",
                 ("Target", g2), "check_square", ui.GOOD))
    k2.html(tile("Default rate",
                 "none" if not cur["accepted"] else f"{cur['default_rate']:.1%}",
                 f"vs {BASE_DR:.1%} today" if not cur["accepted"]
                 else f"{(cur['default_rate'] / BASE_DR - 1):+.0%} vs {BASE_DR:.1%} today", ("Target", g1), "alert", ui.BAD))
    k3.html(tile("Expected profit", m(cur["profit"]), f"{(cur['profit'] - base['profit']) / 1e6:+,.2f}M vs accepting all",
                 icon_name="trend"))
    k4.html(tile("Credit loss", m(cur["loss"]), f"{(cur['loss'] / base['loss'] - 1):+.0%} vs accepting all",
                 icon_name="trend_down", accent=ui.BAD))

s = sweep(L, lgd, margin, GRID)
feas = s[(s["approval_rate"] >= APPROVAL_TARGET) & (s["default_rate"] <= DR_TARGET)]
best = s.loc[s["profit"].idxmax()]

with c1.container(key="card_tradeoff"):
    ui.card_title("Volume against risk", "target",
                  f"Each point is a cut-off. Green area meets both targets"
                  + (f": cut-offs {feas['threshold'].min():.2f} to {feas['threshold'].max():.2f}." if len(feas)
                     else ": no cut-off meets both."))
    f = go.Figure()
    f.add_shape(type="rect", x0=APPROVAL_TARGET, x1=1.005, y0=0, y1=DR_TARGET, fillcolor="#DDF3E4", opacity=0.7,
                line_width=0, layer="below")
    f.add_trace(go.Scatter(x=s["approval_rate"], y=s["default_rate"], mode="lines", line=dict(color=ui.BLUE, width=2),
                           customdata=s[["threshold", "profit"]].to_numpy(),
                           hovertemplate="cut-off %{customdata[0]:.2f}<br>approval %{x:.1%}<br>"
                                         "default rate %{y:.1%}<extra></extra>"))
    for x, yv, txt, col, pos in [(1.0, BASE_DR, "Today: accept all", ui.INK_3, "bottom left"),
                                 (cur["approval"], cur["default_rate"], f"Selected {t:.2f}", ui.INK, "top left")]:
        f.add_trace(go.Scatter(x=[x], y=[yv], mode="markers+text", text=[txt], textposition=pos,
                               textfont=dict(size=13, color=col), hoverinfo="skip",
                               marker=dict(size=11, color=col, line=dict(color="#fff", width=2))))
    ui.plotly_base(f, 560)
    f.update_xaxes(title=dict(text="approval rate", font=dict(size=13)), tickformat=".0%", gridcolor=ui.LINE,
                   range=[max(0.0, s["approval_rate"][s["approval_rate"] > 0].min() - 0.03), 1.02])
    f.update_yaxes(title=dict(text="default rate of accepted loans", font=dict(size=13)), tickformat=".0%",
                   gridcolor=ui.LINE, rangemode="tozero")
    st.plotly_chart(f, config={"displayModeBar": False}, width="stretch", key="tradeoff")

with c2.container(key="card_profit"):
    ui.card_title("Expected profit by cut-off", "trend",
                  f"Margin {margin:.0%} a year, LGD {lgd:.0%}. Highest at {best['threshold']:.2f} "
                  f"({m(best['profit'])}).")
    g = go.Figure()
    g.add_trace(go.Scatter(x=s["threshold"], y=s["profit"] / 1e6, mode="lines", line=dict(color=ui.BLUE, width=2),
                           fill="tozeroy", fillcolor="rgba(37,106,191,0.08)",
                           hovertemplate="cut-off %{x:.2f}<br>profit CZK %{y:,.2f}M<extra></extra>"))
    g.add_hline(y=base["profit"] / 1e6, line=dict(color=ui.INK_3, dash="dash", width=1.5),
                annotation_text=f"today: accept all, {m(base['profit'])}", annotation_position="bottom right",
                annotation_font=dict(size=12, color=ui.INK_3))
    g.add_vline(x=t, line=dict(color=ui.INK, width=1.5))
    g.add_trace(go.Scatter(x=[t], y=[cur["profit"] / 1e6], mode="markers", hoverinfo="skip",
                           marker=dict(size=11, color=ui.INK, line=dict(color="#fff", width=2))))
    ui.plotly_base(g, 560)
    g.update_xaxes(title=dict(text="cut-off (accept if PD below)", font=dict(size=13)), gridcolor=ui.LINE)
    g.update_yaxes(title=dict(text="CZK millions", font=dict(size=13)), gridcolor=ui.LINE)
    st.plotly_chart(g, config={"displayModeBar": False}, width="stretch", key="profit")


st.write("")

# ---- scenarios + impact ---------------------------------------------------------------------------------
c_im, c_sc = st.columns([1.35, 2.65], gap="medium")

with c_sc.container(key="card_scen"):
    ui.card_title("Scenarios", "table", f"Targets: default rate at most {DR_TARGET:.1%}, approval at least "
                  f"{APPROVAL_TARGET:.0%}. Built-in rows use the current margin and LGD. Amounts in CZK millions.")
    rows = [("Today: accept all", base), ("Profit maximum", evaluate(float(best["threshold"]), margin, lgd))]
    if len(feas):
        rows.append(("Best within both targets", evaluate(float(feas.loc[feas["profit"].idxmax(), "threshold"]), margin, lgd)))
    rows += [(f"Saved {i + 1}", r) for i, r in enumerate(st.session_state.get("scenarios", []))]

    def targets(r):
        d_ok, a_ok = goals(r)
        word, kind = {(True, True): ("both met", "approve"), (True, False): ("default only", "refer"),
                      (False, True): ("approval only", "refer"), (False, False): ("neither", "reject")}[(d_ok, a_ok)]
        bg, fg = ui.DECISION_STYLE[kind][:2]
        return (f'<span style="background:{bg};color:{fg};border-radius:999px;padding:1px 10px;font-size:0.85rem;'
                f'font-weight:650">{word}</span>')

    def rate(r):
        return "none" if not r["accepted"] else f"{r['default_rate']:.1%}"

    def cut(r):
        return "none" if r["threshold"] > 1 else f"{r['threshold']:.2f}"

    cols = "2fr 0.7fr 1fr 0.9fr 0.8fr 1fr 0.8fr 1.2fr"
    body = "".join(
        f'<div class="row" style="grid-template-columns:{cols};{"background:#F1F4F9;" if abs(r["threshold"] - active) < 1e-9 else ""}">'
        f'<span><b>{html.escape(name)}</b>{" <span class=muted>(active)</span>" if abs(r["threshold"] - active) < 1e-9 else ""}</span>'
        f'<span class="num">{cut(r)}</span>'
        f'<span class="num">{r["margin"]:.0%}, {r["lgd"]:.0%}</span>'
        f'<span class="num">{r["approval"]:.1%}</span><span class="num">{rate(r)}</span>'
        f'<span class="num">{r["loss"] / 1e6:,.2f}</span><span class="num"><b>{r["profit"] / 1e6:,.2f}</b></span>'
        f'<span>{targets(r)}</span></div>'
        for name, r in rows)
    st.html(f"""<style>
      .sc {{ font-size:0.98rem; color:{ui.INK}; font-variant-numeric: tabular-nums; }}
      .sc .row {{ display:grid; gap:10px; align-items:center; padding:9px 12px; border-bottom:1px solid {ui.LINE}; }}
      .sc .row > span {{ white-space:nowrap; }}
      .sc .hdr {{ color:{ui.INK_2}; font-weight:600; background:#F6F8FB; border-radius:8px 8px 0 0; }}
      .sc .num {{ text-align:right; }} .sc .muted {{ color:{ui.INK_3}; font-weight:400; }}
    </style><div class="sc"><div class="row hdr" style="grid-template-columns:{cols}"><span>Scenario</span>
      <span class="num">Cut-off</span><span class="num">Margin, LGD</span><span class="num">Approval</span>
      <span class="num">Default</span><span class="num">Credit loss</span><span class="num">Profit</span>
      <span>Targets</span></div>{body}</div>""")
    if not st.session_state.get("scenarios"):
        st.caption("Move the sliders and press Save scenario to compare policies side by side.")

with c_im.container(key="card_impact"):
    ui.card_title("Impact", "shield", f"Cut-off {t:.2f} compared with accepting every loan")
    n_def, n_good = int(y.sum()), int((y == 0).sum())
    st.html(
        f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">'
        f'<div style="background:#EAF6EE;border-radius:10px;padding:12px"><div style="font-size:1.9rem;font-weight:700;'
        f'color:#155E33">{cur["defaults_avoided"]}<span style="font-size:1rem;font-weight:500"> of {n_def}</span></div>'
        f'<div style="color:#155E33">defaults avoided</div></div>'
        f'<div style="background:#FBE4E4;border-radius:10px;padding:12px"><div style="font-size:1.9rem;font-weight:700;'
        f'color:#8E1F1F">{cur["good_declined"]}<span style="font-size:1rem;font-weight:500"> of {n_good}</span></div>'
        f'<div style="color:#8E1F1F">good loans turned away</div></div></div>'
        f'<div class="kv" style="display:grid;grid-template-columns:auto 1fr;row-gap:8px;column-gap:12px;margin-top:14px;'
        f'font-size:0.98rem"><span style="color:{ui.INK_2}">Losses avoided</span>'
        f'<span style="text-align:right;font-weight:600">{m(cur["loss_avoided"])}</span>'
        f'<span style="color:{ui.INK_2}">Margin given up</span>'
        f'<span style="text-align:right;font-weight:600">{m(cur["margin_forgone"])}</span>'
        f'<span style="color:{ui.INK_2}">Net effect on profit</span>'
        f'<span style="text-align:right;font-weight:700">{m(cur["profit"] - base["profit"])}</span></div>')
