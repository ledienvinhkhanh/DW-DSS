"""Loan Decision Assistant: credit officers and branch managers (operational, one application at a time).

Answers business question Q3 (probability that an applicant defaults, and why).
Supports G3 (a recommendation in seconds) and G4 (one model and one cut-off for every branch).
"""
import html
import json
import re

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import decisions as store
from app import scoring, ui
from app.data import MODELS, data_as_of, loans, policy_threshold

LABELS = {"approve": "Accept", "refer": "Refer", "reject": "Decline"}
BANNER = {"approve": ("check", "#EAF6EE", "#155E33"), "refer": ("alert", "#FDF3DA", "#7A4E00"),
          "reject": ("cross", "#FBE4E4", "#8E1F1F")}
OUTCOME = {"A": ("Repaid", ui.GOOD), "B": ("Not repaid", ui.BAD), "C": ("Running, on time", ui.GOOD),
           "D": ("In arrears", ui.BAD)}
GRADE_RISK = {"A": "very low risk", "B": "low risk", "C": "low risk", "D": "moderate risk", "E": "high risk"}
GRADE_RATE = {b["band"]: b["default_rate"] for b in json.loads((MODELS / "metrics_scoring.json").read_text())["bands"]}

as_of = data_as_of().date()
thr = policy_threshold()
hist = loans().set_index("loan_id")
accts = scoring.accounts().set_index("account_id")
e_edge = scoring.band_edges()[-1]

st.html(f"""<style>
[class*="st-key-card_r1"] {{ min-height: 470px; }}
[class*="st-key-card_r2"] {{ min-height: 430px; }}
.kv {{ display: grid; grid-template-columns: auto 1fr; column-gap: 14px; row-gap: 10px; font-size: 0.95rem; }}
.kv .k {{ color: {ui.INK_2}; white-space: nowrap; }}
.kv .v {{ text-align: right; white-space: nowrap; font-weight: 600; color: {ui.INK}; font-variant-numeric: tabular-nums; }}
.kv-title {{ display: flex; align-items: center; gap: 8px; font-weight: 600; color: {ui.INK}; margin: 0 0 12px 0; }}
.split {{ border-left: 1px solid {ui.LINE}; padding-left: 18px; }}
.tbl {{ font-size: 1rem; color: {ui.INK}; font-variant-numeric: tabular-nums; }}
.tbl .row {{ display: grid; grid-template-columns: 1fr 1fr 1.3fr 0.9fr 0.7fr 0.6fr 1.3fr; gap: 10px;
             align-items: center; padding: 9px 12px; border-bottom: 1px solid {ui.LINE}; }}
.tbl .hdr {{ color: {ui.INK_2}; font-weight: 600; background: #F6F8FB; border-radius: 8px 8px 0 0; }}
.tbl .num {{ text-align: right; }}
.why li {{ margin: 0 0 6px 0; color: {ui.INK}; }}
</style>""")


def czk(x: float) -> str:
    return f"CZK {x:,.0f}"


@st.cache_data(show_spinner=False)
def model_version() -> str:
    return store.model_version(MODELS / "pd_model.joblib")


# ---- header -------------------------------------------------------------------------------------------
with st.container(key="hero_loan"):
    h_title, h_pick = st.columns([1.6, 1], vertical_alignment="bottom")
    h_title.html(ui.hero_title(["Operational", "Credit officers and branch managers"], "Loan Decision Assistant",
                               "Credit assessment and an explainable recommendation for one application."))
    account_id = h_pick.selectbox(
        "Applicant", accts.index.tolist(), key="lda_account",
        format_func=lambda a: f"Account {a}, {accts.loc[a, 'district_name']}, "
                              f"{'female' if accts.loc[a, 'gender'] == 'F' else 'male'}, born {accts.loc[a, 'birth_date']:%Y}",
        help="Type an account number or a district to search.")
a = accts.loc[account_id]

st.write("")

# ---- row 1: applicant & loan | credit risk assessment --------------------------------------------------
c_app, c_risk = st.columns([1.22, 1], gap="medium")

with c_app.container(key="card_r1_app"):
    ui.card_title("Applicant and loan", "person")
    i1, i2, i3 = st.columns([1.3, 1, 1])
    amount = i1.number_input("Loan amount (CZK)", min_value=5_000, max_value=600_000, value=100_000, step=5_000,
                             key="lda_amount")
    term = i2.selectbox("Term", scoring.TERMS, index=2, format_func=lambda m: f"{m} months", key="lda_term")
    first_day = (a.open_date + pd.Timedelta(days=1)).date()
    app_date = i3.date_input("Application date", value=as_of, min_value=first_day, max_value=as_of,
                             key=f"lda_date_{account_id}", format="DD/MM/YYYY")

    features = scoring.application_features(int(account_id), app_date, float(amount), int(term))
    f0 = features.iloc[0]

    def opt(v, fmt):
        return "no data" if pd.isna(v) else fmt(v)

    client = [("Age", f"{int(f0['client_age'])}"), ("Gender", "Female" if a.gender == "F" else "Male"),
              ("District", a.district_name), ("Account age", f"{(pd.Timestamp(app_date) - a.open_date).days // 30} months"),
              ("Card holder", "Yes" if f0["has_card_account"] else "No"),
              ("Monthly instalment", czk(amount / term))]
    activity = [("Income / month", opt(f0["avg_monthly_income_6m"], czk)),
                ("Spending / month", opt(f0["avg_monthly_expense_6m"], czk)),
                ("Instalment / income", opt(f0["payment_to_income"], lambda v: f"{v:.0%}")),
                ("Balance today", opt(f0["last_balance"], czk)),
                ("Lowest balance", opt(f0["min_balance_6m"], czk)),
                ("Below zero, 12 m", opt(f0["neg_balance_share_12m"], lambda v: f"{v:.0%}"))]

    def kv(title, ic, pairs, cls=""):
        return (f'<div class="{cls}"><p class="kv-title">{ui.icon(ic, size=18)}{title}</p><div class="kv">'
                + "".join(f'<span class="k">{k}</span><span class="v">{html.escape(v)}</span>' for k, v in pairs)
                + "</div></div>")

    st.html(f'<div style="display:grid;grid-template-columns:1fr 1.1fr;gap:18px;margin-top:8px">'
            f'{kv("Client", "person", client)}{kv("Account, last 6 months", "bars", activity, "split")}</div>')

res, contrib, secs = scoring.score(features)
pd_value = res["pd"]
grade = scoring.grade_of(pd_value)
kind, why = scoring.recommend(pd_value, thr, bool(f0["has_history_6m"]))

with c_risk.container(key="card_r1_risk"):
    ui.card_title("Credit risk assessment", "shield")
    gap = (pd_value - thr) * 100
    chip_bg, chip_fg = ui.DECISION_STYLE["reject" if gap >= 0 else "approve"][:2]
    st.html(
        f'<div style="display:grid;grid-template-columns:1fr 1.15fr;gap:18px;align-items:start">'
        f'<div><p class="card-sub" style="margin:0">Probability of default</p>'
        f'<div style="font-size:3rem;font-weight:700;color:{ui.INK};line-height:1.15">{pd_value:.1%}</div>'
        f'<span style="background:{chip_bg};color:{chip_fg};border-radius:999px;padding:3px 10px;font-weight:700;'
        f'font-size:0.82rem;white-space:nowrap">{abs(gap):.1f} pp {"above" if gap >= 0 else "below"} the {thr:.0%} cut-off</span></div>'
        f'<div class="split"><p class="card-sub" style="margin:0 0 8px 0">Risk grade</p>'
        f'<div style="display:flex;align-items:center;gap:12px">{ui.grade_badge(grade, big=True)}'
        f'<span style="color:{ui.INK_2};font-size:0.88rem;line-height:1.35"><b style="color:{ui.INK}">'
        f'{GRADE_RISK[grade].capitalize()}</b><br>{GRADE_RATE[grade]:.1%} of past loans in this grade defaulted</span>'
        f'</div></div></div>'
        + ui.pd_scale(pd_value, e_edge, thr))
    ic, bg, fg = BANNER[kind]
    st.html(f'<div style="display:flex;gap:14px;align-items:center;background:{bg};border-radius:12px;'
            f'padding:16px 18px;margin-top:14px">{ui.icon(ic, fg, 34)}<div>'
            f'<div style="font-size:1.35rem;font-weight:750;color:{fg};letter-spacing:0.02em">'
            f'{LABELS[kind].upper()}</div><div style="color:{fg};font-size:0.98rem">{html.escape(why)}</div></div></div>'
            f'<p class="card-sub" style="margin:12px 0 0 0">Scored in {secs * 1000:.0f} ms with the model '
            f'used by every branch.</p>')

st.write("")

# ---- row 2: risk drivers | decision --------------------------------------------------------------------
c_shap, c_dec = st.columns([1.15, 1], gap="medium")


def by_factor(c: pd.DataFrame) -> pd.DataFrame:
    """Merge the 3/6/12-month versions of one measure into a single factor. SHAP values add up, so the
    factor's effect is the sum; this avoids showing 'lowest balance (3 m)' raising risk while the same
    balance over 6 m lowers it. The 6-month value is shown as the factor's value."""
    c = c.assign(family=c["feature"].str.replace(r"_(3|6|12)m$", "", regex=True),
                 windowed=c["feature"].str.contains(r"_(?:3|6|12)m$"),
                 rep=~c["feature"].str.contains(r"_(?:3|12)m$"))
    rows = []
    for fam, g in c.groupby("family", sort=False):
        r = g[g["rep"]].iloc[0] if g["rep"].any() else g.iloc[0]
        label = re.sub(r", last \d+ months$", "", r["label"])
        value = r["value_text"] + (" (6 m)" if r["windowed"] and len(g) > 1 else "")
        rows.append(dict(feature=r["feature"], label=label, value=r["value"], value_text=value, shap=g["shap"].sum()))
    out = pd.DataFrame(rows)
    return out.reindex(out["shap"].abs().sort_values(ascending=False).index)


factors = by_factor(contrib)
top = factors.head(6)

with c_shap.container(key="card_r2_shap"):
    ui.card_title("Key risk drivers", "bars", "How much each factor moves this applicant's risk (SHAP, 3, 6 and 12-month versions of a measure combined)")
    rows = top[::-1]
    fig = go.Figure(go.Bar(
        x=rows["shap"].tolist(), y=list(range(len(rows))), orientation="h",
        marker=dict(color=[ui.RISK_UP if s > 0 else ui.RISK_DOWN for s in rows["shap"]], cornerradius=3),
        text=[f"{s:+.2f}" for s in rows["shap"]], textposition="outside", cliponaxis=False,
        textfont=dict(size=13, color=ui.INK_2), customdata=rows["value_text"].tolist(),
        hovertemplate="value %{customdata}<br>effect %{x:+.2f}<extra></extra>"))
    lim = float(rows["shap"].abs().max()) * 1.6  # room for the value labels on both sides
    fig.update_yaxes(tickvals=list(range(len(rows))), tickfont=dict(size=14, color=ui.INK),
                     ticktext=[f"{l}  <span style='color:{ui.INK_3}'>{v}</span>"
                               for l, v in zip(rows["label"], rows["value_text"])])
    fig.update_xaxes(range=[-lim, lim], zeroline=True, zerolinecolor=ui.INK_3, gridcolor=ui.LINE,
                     tickfont=dict(size=12), title=dict(text="lowers risk          raises risk",
                                                        font=dict(size=13, color=ui.INK_3)))
    ui.plotly_base(fig, 350)
    fig.update_layout(bargap=0.4)
    st.plotly_chart(fig, config={"displayModeBar": False}, width="stretch", key="shap")

with c_dec.container(key="card_r2_dec"):
    ui.card_title("Decision", "gavel")
    decision = st.segmented_control("Decision", list(LABELS), format_func=LABELS.get, default=kind,
                                    key=f"lda_choice_{kind}", label_visibility="collapsed", width="stretch") or kind

    ups = top[top["shap"] > 0].head(2)
    downs = top[top["shap"] < 0].head(1)
    points = [why] + [f"{r.label} is {r.value_text}, which raises the risk." for r in ups.itertuples()] \
                   + [f"{r.label} is {r.value_text}, which lowers the risk." for r in downs.itertuples()]
    st.html(f'<p style="font-weight:600;margin:6px 0 6px 0">Rationale</p><ul class="why" style="margin:0 0 4px 0;'
            f'padding-left:20px">' + "".join(f"<li>{html.escape(p)}</li>" for p in points) + "</ul>")

    override = decision != kind
    comment = st.text_input("Comment", key="lda_comment", label_visibility="collapsed",
                            placeholder="Comment (required when you go against the recommendation)")
    status, reason, _ = store.route(decision, kind, amount, store.OFFICER)
    s1, s2 = st.columns([1.6, 1], vertical_alignment="center")
    s1.caption("Final once submitted." if status != "pending"
               else "Will wait for Credit Risk review: " + reason.split(";")[0] + ".")
    if s2.button("Submit decision", type="primary", width="stretch", disabled=override and not comment.strip()):
        row = store.record(
            maker=store.OFFICER, account_id=int(account_id), application_date=app_date, amount=float(amount),
            term_months=int(term), model_name=scoring.load_model()["name"], model_version=model_version(),
            policy_threshold=thr, pd_value=pd_value, grade=grade, recommendation=kind, recommendation_reason=why,
            features_json=f0.to_json(), top_reasons_json=top[["feature", "value", "shap"]].to_json(orient="records"),
            officer_decision=decision, comment=comment)
        st.session_state["lda_last"] = row
    last = st.session_state.get("lda_last")
    if last and last["account_id"] == int(account_id):
        word = {"approved": "Accepted", "rejected": "Declined", "pending": "Pending review"}[last["initial_status"]]
        st.html(f'<p style="margin:8px 0 0 0;color:{ui.INK_2}">Recorded as <b style="color:{ui.INK}">{word}</b> '
                f'(decision {last["decision_id"]}, {last["recorded_at"]:%d %b %H:%M}).</p>')

st.write("")

# ---- row 3: similar past borrowers (spec 3.7: compare with similar past loans) --------------------------
with st.container(key="card_similar"):
    sim = scoring.similar_loans(features, k=5).join(hist[["district_name", "loan_date", "status"]], on="loan_id")
    ui.card_title("Similar past borrowers", "people",
                  f"The 5 historical loans closest on amount, term, balances and income: "
                  f"{int(sim['default_label'].sum())} of 5 went bad")
    body = "".join(
        f'<div class="row"><span>Loan {s.loan_id}</span><span>{s.loan_date:%b %Y}</span>'
        f'<span>{html.escape(s.district_name)}</span><span class="num">{ui.fmt_czk(s.amount)}</span>'
        f'<span class="num">{s.pd:.1%}</span><span>{ui.grade_badge(scoring.grade_of(s.pd))}</span>'
        f'<span style="color:{OUTCOME[s.status][1]};font-weight:600">{OUTCOME[s.status][0]}</span></div>'
        for s in sim.itertuples())
    st.html('<div class="tbl"><div class="row hdr"><span>Loan</span><span>Granted</span><span>District</span>'
            '<span class="num">Amount</span><span class="num">PD</span><span>Grade</span><span>Outcome</span></div>'
            f'{body}</div>')
