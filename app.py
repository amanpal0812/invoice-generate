"""Simple Dim-Colored Growth & Loss Dashboard."""

import csv
import html
import os

import altair as alt
import pandas as pd
import streamlit as st

INVOICE_FILE = "invoices.csv"
DIM_CARDS = {
    "blue": ("#566d87", "#eef2f6", "#d2dce6"),
    "sage": ("#557a67", "#edf4f0", "#cfe0d7"),
    "rose": ("#8e5b63", "#f5edef", "#e5d2d6"),
    "sand": ("#8a7352", "#f5f1eb", "#e3dacb"),
    "lavender": ("#6d5f7d", "#f2eff5", "#dcd5e4"),
}
SEARCH_ICON = (
    '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#566d87" '
    'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
    '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>'
)
CHART_ICON = (
    '<svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="#f8fafc" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/></svg>'
)


def load_sales():
    """Load non-customer billing fields from invoices.csv and compute growth/loss."""
    if not os.path.exists(INVOICE_FILE):
        return pd.DataFrame()
    with open(INVOICE_FILE, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)[["Invoice No", "Date", "Items", "Subtotal", "Discount", "GST", "Total"]]
    for col in ["Subtotal", "Discount", "GST", "Total"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

    df["Growth / Loss"] = df["Total"].diff().fillna(0.0)
    df["Status"] = df["Growth / Loss"].apply(lambda v: "Growth" if v > 0 else ("Loss" if v < 0 else "Start"))
    return df


def render_cards(cards):
    """Render soft dim-colored metric cards without dark/black text."""
    blocks = []
    for title, value, sub, key in cards:
        fg, bg, bd = DIM_CARDS[key]
        blocks.append(
            f'<div style="flex:1;min-width:160px;background:{bg};border:1px solid {bd};'
            f'border-left:4px solid {fg};border-radius:12px;padding:12px 14px;">'
            f'<div style="font-size:12px;font-weight:700;color:{fg};text-transform:uppercase;">{html.escape(title)}</div>'
            f'<div style="font-size:22px;font-weight:700;color:#4a5568;margin:4px 0;">{html.escape(str(value))}</div>'
            f'<div style="font-size:12px;color:#6b7280;">{html.escape(sub)}</div></div>'
        )
    st.markdown(f'<div style="display:flex;gap:12px;flex-wrap:wrap;margin-bottom:14px;">{"".join(blocks)}</div>', unsafe_allow_html=True)


def main():
    st.set_page_config(page_title="Growth & Loss Dashboard", page_icon="📉", layout="wide")
    st.markdown(
        f"""
        <style>
        .stApp {{ background: #f4f6f8; color: #4a5568; }}
        .hero {{ display:flex;align-items:center;gap:12px;background:linear-gradient(135deg,#7c90a0,#7a9b8e);
                 padding:16px 20px;border-radius:14px;color:#f8fafc;margin-bottom:14px; }}
        .search-lbl {{ display:flex;align-items:center;gap:8px;color:#566d87;font-weight:600;margin-bottom:-8px; }}
        </style>
        <div class="hero">{CHART_ICON}
          <div><div style="font-size:24px;font-weight:700;">Sales Growth &amp; Loss Dashboard</div>
          <div style="font-size:13px;color:#eef2f6;">Simple revenue, growth, and loss overview</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    df = load_sales()
    if df.empty:
        st.info("No sales data found in invoices.csv yet.")
        return

    st.markdown(f'<div class="search-lbl">{SEARCH_ICON}<span>Search Records</span></div>', unsafe_allow_html=True)
    query = st.text_input("Search", label_visibility="collapsed", placeholder="Search invoice no, date, or item...", key="search_box").strip().lower()
    if query:
        mask = df[["Invoice No", "Date", "Items", "Status"]].astype(str).apply(lambda c: c.str.lower().str.contains(query, regex=False)).any(axis=1)
        df = df[mask]

    if df.empty:
        st.warning("No matching records found.")
        return

    net_change = df["Total"].iloc[-1] - df["Total"].iloc[0] if len(df) > 1 else 0.0
    net_pct = (net_change / df["Total"].iloc[0] * 100) if len(df) > 1 and df["Total"].iloc[0] else 0.0
    render_cards([
        ("Total Sales", f"Rs. {df['Total'].sum():,.2f}", f"{len(df)} record(s)", "blue"),
        ("Net Growth / Loss", f"{net_change:+,.2f}", f"{net_pct:+.1f}% vs first", "sage" if net_change >= 0 else "rose"),
        ("Average Sale", f"Rs. {df['Total'].mean():,.2f}", "Per invoice", "lavender"),
        ("Total GST", f"Rs. {df['GST'].sum():,.2f}", f"Discounts: Rs. {df['Discount'].sum():,.2f}", "sand"),
    ])

    c1, c2 = st.columns(2)
    axis_cfg = alt.Axis(labelColor="#5a6778", titleColor="#5a6778", gridColor="#e2e8f0")
    growth_chart = (
        alt.Chart(df).mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5, opacity=0.85)
        .encode(
            x=alt.X("Invoice No:N", sort=None, axis=axis_cfg),
            y=alt.Y("Growth / Loss:Q", axis=axis_cfg),
            color=alt.Color("Status:N", scale=alt.Scale(domain=["Growth", "Loss", "Start"], range=["#6b9b83", "#b3747d", "#7b91a8"])),
            tooltip=["Invoice No", "Total", "Growth / Loss", "Status"],
        ).properties(title=alt.Title("Growth vs Loss (Rs.)", color="#566d87"), height=250)
    )
    trend_chart = (
        alt.Chart(df).mark_area(line={"color": "#5f7d99"}, color="#c6d4e1", opacity=0.6)
        .encode(
            x=alt.X("Invoice No:N", sort=None, axis=axis_cfg),
            y=alt.Y("Total:Q", axis=axis_cfg),
            tooltip=["Invoice No", "Date", "Total"],
        ).properties(title=alt.Title("Sales Trend (Rs.)", color="#566d87"), height=250)
    )
    c1.altair_chart(growth_chart, width="stretch")
    c2.altair_chart(trend_chart, width="stretch")

    styled = (
        df.style
        .set_properties(subset=["Invoice No", "Date"], **{"background-color": "#eef2f6", "color": "#566d87"})
        .set_properties(subset=["Items"], **{"background-color": "#f2eff5", "color": "#6d5f7d"})
        .set_properties(subset=["Subtotal", "Total"], **{"background-color": "#edf4f0", "color": "#557a67"})
        .set_properties(subset=["Discount"], **{"background-color": "#f5edef", "color": "#8e5b63"})
        .set_properties(subset=["GST"], **{"background-color": "#f5f1eb", "color": "#8a7352"})
        .set_properties(subset=["Growth / Loss", "Status"], **{"background-color": "#eef3f7", "color": "#566d87"})
    )
    st.dataframe(styled, hide_index=True, width="stretch")


if __name__ == "__main__":
    main()
