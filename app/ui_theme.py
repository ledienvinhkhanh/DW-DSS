import streamlit as st

COLORS = {
    "primary": "#0F4C81",     # Xanh Navy chủ đạo
    "secondary": "#2B6CB0",
    "accent": "#0D9488",      # Teal
    "danger": "#DC2626",      # Đỏ (Rủi ro cao / Reject)
    "warning": "#D97706",     # Vàng (Cảnh báo)
    "success": "#059669",     # Xanh lá (An toàn / Approve)
    "muted": "#64748B",       # Chữ phụ
    "card_bg": "#FFFFFF",     # Nền thẻ
    "border": "#E2E8F0",      # Viền
}

ALERT_BADGES = {
    "red": "🔴 Red",
    "amber": "🟡 Amber",
    "green": "🟢 Green",
}

ALERT_COLOR_MAP = {
    "red": COLORS["danger"],
    "amber": COLORS["warning"],
    "green": COLORS["success"],
}

SHAP_COLOR_MAP = {
    "raises risk": COLORS["danger"],
    "lowers risk": COLORS["success"],
}

PLOTLY_TEMPLATE = "plotly_white"


def style_fig(fig, height: int | None = None):
    """Áp dụng style chung cho mọi biểu đồ Plotly."""
    fig.update_layout(
        template=PLOTLY_TEMPLATE,
        margin=dict(t=45, b=20, l=10, r=10),
        font=dict(family="sans-serif", size=13),
        title_font=dict(size=16, color=COLORS["primary"]),
        paper_bgcolor=COLORS["card_bg"],
        plot_bgcolor=COLORS["card_bg"],
    )
    if height:
        fig.update_layout(height=height)
    return fig


def apply_theme(page_title: str = "Retail Credit DSS"):
    """Gọi ở đầu mỗi trang."""
    st.set_page_config(page_title=page_title, layout="wide")

    st.markdown(
        f"""
        <style>
            .stDeployButton {{display: none;}}
            .block-container {{
                padding-top: 2rem;
                padding-bottom: 2rem;
            }}
            section[data-testid="stSidebar"] {{
                border-right: 1px solid {COLORS['border']};
            }}
            div[data-testid="stMetric"] {{
                background-color: {COLORS['card_bg']};
                border: 1px solid {COLORS['border']};
                border-left: 4px solid {COLORS['primary']};
                padding: 14px 18px;
                border-radius: 8px;
                box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
            }}
            div[data-testid="stMetricLabel"] {{
                font-size: 0.85rem;
                font-weight: 600;
                color: {COLORS['muted']};
                text-transform: uppercase;
                letter-spacing: 0.03em;
            }}
            div[data-testid="stMetricValue"] {{
                font-size: 1.75rem;
                font-weight: 700;
            }}
            div[data-testid="stDataFrame"],
            div[data-testid="stPlotlyChart"] {{
                background-color: {COLORS['card_bg']};
                border: 1px solid {COLORS['border']};
                border-radius: 8px;
                padding: 8px;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )