"""Design system: colours, type, page CSS, hero header, cards, KPI tiles, badges, icons, Plotly defaults.

Look: "private bank". IBM Plex Sans for titles, text and figures, IBM Plex Mono available for code, a deep
navy hero band per page, borderless white cards on soft layered shadows, one royal-blue accent.
Fonts are loaded in .streamlit/config.toml; without internet the system fonts take over.
"""
import base64
import html

import streamlit as st

# ---- tokens ---------------------------------------------------------------------------------------------
INK = "#0E1628"
INK_2 = "#4A5568"
INK_3 = "#8E99AB"
LINE = "#E9EDF3"
SURFACE = "#FFFFFF"
CANVAS = "#F4F5F9"
BLUE = "#2952E3"        # primary accent
BLUE_SOFT = "#B7C8FB"
BLUE_TINT = "#EEF2FE"
NAVY = "#0B1533"
GOOD = "#0E8A5F"
BAD = "#D93A3F"
SANS = "'IBM Plex Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
MONO = "'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, monospace"

# Sequential blue ramp (light -> dark) for magnitude on the map
BLUES = ["#e6effb", "#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]

# Risk grade badges: (background, text). The letter itself is the label, colour only reinforces it.
GRADE_STYLE = {
    "A": ("#D9F2E6", "#0E6B48"),
    "B": ("#E5F3D6", "#3F6212"),
    "C": ("#FBF0C9", "#7A5900"),
    "D": ("#FDE2CF", "#8A3B0A"),
    "E": ("#FADADB", "#9B1C22"),
}

SHADOW = "0 1px 2px rgba(14,22,40,0.04), 0 10px 30px -12px rgba(14,22,40,0.14)"

CSS = f"""
<style>
.block-container {{ padding: 1.4rem 2.4rem 3rem 2.4rem; max-width: 100%; }}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stAppViewContainer"] {{
    background: radial-gradient(1200px 500px at 85% -10%, rgba(41,82,227,0.07), transparent 60%), {CANVAS}; }}
h1, h2, h3 {{ color: {INK}; letter-spacing: -0.015em; }}
.num, .kpi-value, .tabnum {{ font-variant-numeric: tabular-nums; }}

/* ---- hero band: any container created with key="hero_*" ---- */
[class*="st-key-hero"] {{
    position: relative; overflow: hidden; border-radius: 24px; padding: 26px 30px 24px 30px;
    background:
      radial-gradient(420px 220px at 92% 0%, rgba(127,166,255,0.35), transparent 70%),
      radial-gradient(300px 300px at 8% 130%, rgba(127,166,255,0.18), transparent 70%),
      linear-gradient(120deg, {NAVY} 0%, #14275E 55%, #22409A 100%);
    box-shadow: 0 18px 40px -18px rgba(11,21,51,0.55);
}}
[class*="st-key-hero"]::after {{   /* fine ring ornament */
    content: ""; position: absolute; right: -90px; top: -120px; width: 380px; height: 380px; border-radius: 50%;
    border: 1px solid rgba(255,255,255,0.10); box-shadow: 0 0 0 46px rgba(255,255,255,0.025);
    pointer-events: none; }}
[class*="st-key-hero"] label p, [class*="st-key-hero"] [data-testid="stWidgetLabel"] p {{ color: #C8D4F4 !important; }}
[class*="st-key-hero"] [data-testid="stCheckbox"] p {{ color: #DCE5FB !important; }}
.hero-eyebrow {{ display: flex; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }}
.hero-chip {{ font-size: 0.78rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase;
             color: #DCE5FB; background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.14);
             padding: 4px 10px; border-radius: 999px; }}
.hero-chip.solid {{ background: #7FA6FF; color: {NAVY}; border-color: #7FA6FF; }}
.hero-title {{ font-family: {SANS}; font-weight: 600; font-size: 2.65rem; line-height: 1.05; color: #FFFFFF;
              margin: 0; letter-spacing: -0.025em; }}
.hero-sub {{ color: #B9C7EE; margin: 10px 0 0 0; font-size: 1.02rem; }}

/* ---- white cards: any container created with key="card_*" ---- */
[class*="st-key-card"] {{
    background: {SURFACE}; border: none; border-radius: 20px; padding: 20px 24px 16px 24px;
    box-shadow: {SHADOW}; transition: box-shadow .2s ease;
}}
[class*="st-key-card"]:hover {{ box-shadow: 0 1px 2px rgba(14,22,40,0.05), 0 16px 36px -14px rgba(14,22,40,0.20); }}
.card-title {{ font-weight: 700; font-size: 1.15rem; color: {INK}; margin: 0; letter-spacing: -0.01em; }}
.card-sub {{ font-size: 0.9rem; color: {INK_3}; margin: 0 0 6px 0; }}
.icon-chip {{ width: 38px; height: 38px; border-radius: 12px; background: {BLUE_TINT}; display: inline-flex;
             align-items: center; justify-content: center; flex-shrink: 0; }}
.section-label {{ font-size: 0.78rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: {INK_3}; }}

/* ---- buttons and inputs ---- */
.stButton button[kind="primary"], .stDownloadButton button[kind="primary"] {{
    background: linear-gradient(135deg, #2952E3, #3B6BFF); border: none; box-shadow: 0 6px 16px -6px rgba(41,82,227,0.6); }}
.stButton button, .stDownloadButton button {{ border-radius: 12px; font-weight: 600; }}
[data-baseweb="select"] > div, [data-testid="stNumberInputContainer"], [data-testid="stDateInputField"],
[data-testid="stTextInputRootElement"] {{ border-radius: 12px !important; }}

/* ---- sidebar ---- */
[data-testid="stSidebar"] {{ border-right: none; background: linear-gradient(180deg, #0A1230 0%, #0E1A42 60%, #13235A 100%); }}
[data-testid="stSidebarHeader"] {{ height: auto; padding: 30px 16px 10px 16px; justify-content: center; position: relative; }}
[data-testid="stSidebarHeader"] > div:first-child {{ width: 100%; display: flex; justify-content: center; }}
[data-testid="stSidebarLogo"] {{ height: 132px !important; max-height: none !important; width: auto; max-width: 100%; }}
[data-testid="stSidebarCollapseButton"] {{ position: absolute; top: 12px; right: 12px; }}
[data-testid="stSidebarNav"] {{ padding-top: 22px; }}
[data-testid="stSidebarNavItems"] {{ padding: 0 14px; }}
[data-testid="stSidebarNavLink"] {{ padding: 13px 16px !important; margin: 5px 0; border-radius: 14px; gap: 14px;
                                    min-height: 58px; transition: background .15s ease; }}
[data-testid="stSidebarNavLink"] span {{ font-size: 1.06rem !important; line-height: 1.3; color: #B9C7EE;
                                         white-space: nowrap; overflow: visible; }}
[data-testid="stSidebarNavLink"] [data-testid="stIconMaterial"] {{ font-size: 1.7rem !important; width: 1.8rem; color: #8FA6DA; }}
[data-testid="stSidebarNavLink"][aria-current="page"] {{
    background: linear-gradient(90deg, rgba(127,166,255,0.24), rgba(127,166,255,0.06));
    box-shadow: inset 3px 0 0 #7FA6FF; }}
[data-testid="stSidebarNavLink"][aria-current="page"] span {{ font-weight: 700; color: #FFFFFF; }}
[data-testid="stSidebarNavLink"][aria-current="page"] [data-testid="stIconMaterial"] {{ color: #FFFFFF; }}
[data-testid="stSidebarNavLink"]:hover {{ background: rgba(255,255,255,0.06); }}
[data-testid="stSidebarNavSeparator"] {{ display: none; }}

/* ---- KPI tiles ---- */
.kpi {{ position: relative; background: {SURFACE}; border-radius: 20px; padding: 18px 22px 14px 22px;
        box-shadow: {SHADOW}; min-height: 176px; box-sizing: border-box; overflow: hidden; }}
.kpi-head {{ display: flex; align-items: center; gap: 10px; }}
.kpi-label {{ font-size: 0.95rem; color: {INK_2}; font-weight: 600; white-space: nowrap; overflow: hidden;
              text-overflow: ellipsis; min-width: 0; }}
.kpi-mid {{ margin-top: 10px; }}
.kpi-value {{ font-size: clamp(1.6rem, 2.1vw, 2.35rem); font-weight: 700; color: {INK}; line-height: 1.1;
              letter-spacing: -0.02em; white-space: nowrap; }}
.kpi-note {{ font-size: 0.86rem; color: {INK_3}; margin-top: 6px; white-space: nowrap; overflow: hidden;
             text-overflow: ellipsis; }}
.kpi-delta {{ font-size: 0.82rem; font-weight: 700; margin-left: 8px; padding: 2px 8px; border-radius: 999px;
              vertical-align: middle; letter-spacing: 0; }}
.kpi img.spark {{ display: block; width: 100%; height: 38px; margin-top: 10px; }}

/* ---- HTML tables used across pages ---- */
.dd .hdr, .tbl .hdr, .sc .hdr, .sim .hdr, .q .hdr {{
    font-size: 0.78rem !important; text-transform: uppercase; letter-spacing: 0.06em; color: {INK_3} !important;
    background: #F7F8FB !important; }}
.dd summary:hover, .tbl .row:not(.hdr):hover, .sc .row:not(.hdr):hover {{ background: #F5F7FC; }}
</style>
"""


def apply_css() -> None:
    st.html(CSS)


# ---- icons (inline SVG as data-URI images, since st.html strips <svg>) ------------------------------------
_ICON_PATHS = {
    "person": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/>',
    "shield": '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/>',
    "bars": '<path d="M5 20V11M12 20V4M19 20v-6"/>',
    "gavel": '<path d="M4 20h10M9 4l6 6M7 6l6-2 4 4-2 6-6-6zM12 11l-6 6"/>',
    "people": '<circle cx="9" cy="8" r="3.2"/><path d="M3 20c0-3.5 2.7-5.5 6-5.5s6 2 6 5.5"/><circle cx="17" cy="9" r="2.6"/><path d="M16 14.6c3 .2 5 2 5 5.4"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.7 2.7L16.5 9"/>',
    "alert": '<path d="M12 3l9.5 17h-19z"/><path d="M12 10v4.5M12 17.5v.5"/>',
    "cross": '<circle cx="12" cy="12" r="9"/><path d="M9 9l6 6M15 9l-6 6"/>',
    "stack": '<path d="M12 3l9 5-9 5-9-5z"/><path d="M3 13l9 5 9-5"/>',
    "coins": '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v6c0 1.7 3.1 3 7 3s7-1.3 7-3V6"/><path d="M5 12v6c0 1.7 3.1 3 7 3s7-1.3 7-3v-6"/>',
    "pulse": '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
    "map": '<path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2z"/><path d="M9 4v14M15 6v14"/>',
    "trend": '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
    "table": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M9 10v10"/>',
    "bell": '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4z"/><path d="M10 20a2 2 0 0 0 4 0"/>',
    "sliders": '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    "wallet": '<rect x="3" y="6" width="18" height="13" rx="3"/><path d="M3 10h18M16 14.5h2"/>',
    "files": '<path d="M9 3h7l4 4v10a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M16 3v4h4"/><path d="M4 8v11a2 2 0 0 0 2 2h9"/>',
    "banknote": '<rect x="2" y="6" width="20" height="12" rx="2"/><circle cx="12" cy="12" r="2.5"/><path d="M6 12h.01M18 12h.01"/>',
    "shield_check": '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
    "check_square": '<rect x="3" y="3" width="18" height="18" rx="4"/><path d="M8 12l3 3 5-6"/>',
    "trend_down": '<path d="M3 7l6 6 4-4 8 8"/><path d="M15 17h6v-6"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "flag": '<path d="M5 21V4"/><path d="M5 4h12l-2.5 4 2.5 4H5"/>',
    "crosshair": '<circle cx="12" cy="12" r="8"/><path d="M12 2v5M12 17v5M2 12h5M17 12h5"/>',
}


def icon(name: str, color: str = BLUE, size: int = 22) -> str:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
           f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{_ICON_PATHS[name]}</svg>')
    return (f'<img alt="" width="{size}" height="{size}" style="vertical-align:middle;flex-shrink:0" '
            f'src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}">')


def icon_chip(name: str, color: str = BLUE, bg: str = BLUE_TINT, size: int = 20) -> str:
    return f'<span class="icon-chip" style="background:{bg}">{icon(name, color, size)}</span>'


# ---- page and card headers --------------------------------------------------------------------------------
def hero_title(eyebrow: list[str], title: str, sub: str = "") -> str:
    """Title block for a hero container (st.container(key="hero_<page>")). First eyebrow chip is highlighted."""
    chips = "".join(f'<span class="hero-chip{" solid" if i == 0 else ""}">{html.escape(c)}</span>'
                    for i, c in enumerate(eyebrow))
    return (f'<div class="hero-eyebrow">{chips}</div><h1 class="hero-title">{html.escape(title)}</h1>'
            + (f'<p class="hero-sub">{html.escape(sub)}</p>' if sub else ""))


def card_title(title: str, icon_name: str, sub: str = "") -> None:
    st.html(f'<div style="display:flex;align-items:center;gap:12px;margin-bottom:{6 if sub else 12}px">'
            f'{icon_chip(icon_name)}<span class="card-title">{html.escape(title)}</span></div>'
            + (f'<p class="card-sub" style="margin:0 0 12px 0">{html.escape(sub)}</p>' if sub else ""))


def card_header(title: str, sub: str = "", icon_name: str = "bars") -> None:
    card_title(title, icon_name, sub)


# ---- KPI tiles --------------------------------------------------------------------------------------------
def sparkline(values, width=240, height=38, color=BLUE, highlight=None) -> str:
    """Inline SVG line with a soft gradient fill; `highlight` = index of the point to mark."""
    vals = [float(v) for v in values]
    idx = [i for i, v in enumerate(vals) if v == v]  # skip NaN (a year with no loans) but keep x positions
    if len(idx) < 2:
        return ""
    lo, hi = min(vals[i] for i in idx), max(vals[i] for i in idx)
    span = (hi - lo) or 1.0
    step = (width - 8) / (len(vals) - 1)
    xy = {i: (4 + i * step, 5 + (height - 10) * (1 - (vals[i] - lo) / span)) for i in idx}
    pts = [xy[i] for i in idx]
    path = " ".join(f"{'M' if k == 0 else 'L'}{x:.1f},{y:.1f}" for k, (x, y) in enumerate(pts))
    area = path + f" L{pts[-1][0]:.1f},{height} L{pts[0][0]:.1f},{height} Z"
    hx, hy = xy.get(idx[-1] if highlight is None else highlight, (-10, -10))
    gid = f"g{abs(hash((color, tuple(vals)))) % 10**8}"
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
           f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{color}" '
           f'stop-opacity="0.28"/><stop offset="1" stop-color="{color}" stop-opacity="0"/></linearGradient></defs>'
           f'<path d="{area}" fill="url(#{gid})"/>'
           f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>'
           f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="4" fill="{color}" stroke="#fff" stroke-width="2"/></svg>')
    return f'<img class="spark" alt="" src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}">'


def kpi(label: str, value: str, note: str = "", delta: str = "", delta_good: bool | None = None,
        spark: str = "", icon_name: str | None = None, accent: str = BLUE) -> str:
    if delta:
        fg, bg = (INK_2, "#EEF1F6") if delta_good is None else ((GOOD, "#DDF3E9") if delta_good else (BAD, "#FBE3E4"))
        d = f'<span class="kpi-delta" style="color:{fg};background:{bg}">{html.escape(delta)}</span>'
    else:
        d = ""
    head = (f'<div class="kpi-head">{icon_chip(icon_name, accent, size=18) if icon_name else ""}'
            f'<div class="kpi-label">{html.escape(label)}</div></div>')
    return (f'<div class="kpi" title="{html.escape(note)}">{head}'
            f'<div class="kpi-mid"><span class="kpi-value">{html.escape(value)}</span>{d}</div>'
            f'<div class="kpi-note">{html.escape(note)}</div>{spark}</div>')


def grade_badge(g: str, big: bool = False) -> str:
    bg, fg = GRADE_STYLE.get(g, ("#EEE", INK))
    pad, fs, w, r = ("6px 16px", "1.6rem", 52, 14) if big else ("1px 8px", "0.86rem", 26, 8)
    return (f'<span style="display:inline-block;min-width:{w}px;text-align:center;padding:{pad};'
            f'border-radius:{r}px;background:{bg};color:{fg};font-weight:700;font-size:{fs}">{g}</span>')


# ---- charts -----------------------------------------------------------------------------------------------
def plotly_base(fig, height: int):
    fig.update_layout(
        height=height, margin=dict(l=8, r=8, t=8, b=8),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=SANS, size=14, color=INK_2),
        hoverlabel=dict(bgcolor="#FFFFFF", font=dict(family=SANS, color=INK, size=13), bordercolor=LINE),
        showlegend=False,
    )
    fig.update_xaxes(gridcolor=LINE, griddash="dot", linecolor=LINE, zerolinecolor=LINE)
    fig.update_yaxes(gridcolor=LINE, griddash="dot", linecolor=LINE, zerolinecolor=LINE)
    return fig


def fmt_czk(x: float) -> str:
    if abs(x) >= 1e6:
        return f"CZK {x / 1e6:,.1f}M"
    if abs(x) >= 1e3:
        return f"CZK {x / 1e3:,.0f}K"
    return f"CZK {x:,.0f}"


# ---- decision components ----------------------------------------------------------------------------------
DECISION_STYLE = {  # (soft background, text colour, label). Internal codes stay approve/refer/reject.
    "approve": ("#DDF3E9", "#0E6B48", "Accept"),
    "refer": ("#FDF0CF", "#7A4E00", "Refer"),
    "reject": ("#FBE3E4", "#9B1C22", "Decline"),
}
RISK_UP, RISK_DOWN = "#E5484D", "#2952E3"  # SHAP: raises risk / lowers risk


def decision_pill(kind: str, size: str = "lg") -> str:
    bg, fg, word = DECISION_STYLE[kind]
    pad, fs = ("6px 14px", "1.15rem") if size == "lg" else ("2px 10px", "0.86rem")
    return (f'<span style="display:inline-block;padding:{pad};border-radius:999px;background:{bg};color:{fg};'
            f'font-weight:700;font-size:{fs};white-space:nowrap">{word}</span>')


def pd_scale(pd_value: float, refer_from: float, reject_from: float, top: float = 0.5) -> str:
    """Horizontal PD scale with the accept / refer / decline zones and a marker at the applicant's PD."""
    def pos(v):
        return min(max(v, 0.0), top) / top * 100
    a, r, m = pos(refer_from), pos(reject_from), pos(pd_value)
    zones = (f'<div style="position:absolute;left:0;width:{a}%;height:100%;background:linear-gradient(90deg,#BFE8D4,#DDF3E9);'
             f'border-radius:6px 0 0 6px"></div>'
             f'<div style="position:absolute;left:{a}%;width:{max(r - a, 0)}%;height:100%;background:#FBE7B5"></div>'
             f'<div style="position:absolute;left:{r}%;right:0;height:100%;background:linear-gradient(90deg,#F8CFD1,#FBE3E4);'
             f'border-radius:0 6px 6px 0"></div>')
    marker = (f'<div style="position:absolute;left:calc({m}% - 9px);top:-4px;width:18px;height:18px;border-radius:50%;'
              f'background:{INK};border:3px solid #fff;box-shadow:0 2px 6px rgba(14,22,40,0.35)"></div>')
    ticks = (f'<span style="position:absolute;left:{a}%;transform:translateX(-100%);padding-right:4px">{refer_from:.1%}</span>'
             f'<span style="position:absolute;left:{r}%;padding-left:4px;color:{INK_2};font-weight:700">cut-off {reject_from:.0%}</span>'
             f'<span style="position:absolute;right:0">{top:.0%}</span>')
    return (f'<div style="margin:16px 0 4px 0"><div style="position:relative;height:10px;border-radius:6px;'
            f'overflow:visible">{zones}{marker}</div>'
            f'<div style="position:relative;height:16px;margin-top:8px;font-size:0.82rem;color:{INK_3}">{ticks}</div></div>')
