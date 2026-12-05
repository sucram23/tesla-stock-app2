from github import Github
import hmac
import json
import pandas as pd
import streamlit as st
import yfinance as tck

st.set_page_config(page_title="Stock & Portfolio Tracker", layout="wide")

# Replace with your exact GitHub username/repo
REPO_NAME = "your-github-username/tesla-stock-app2"
FILE_PATH = "portfolio.json"

DEFAULT_HOLDINGS = [
    {"Ticker": "TSLA", "Shares": 10.0, "Buy Price": 250.00},
    {"Ticker": "AAPL", "Shares": 5.0, "Buy Price": 180.00},
]

def load_holdings_from_github():
    try:
        g = Github(st.secrets["GITHUB_TOKEN"])
        repo = g.get_repo(REPO_NAME)
        contents = repo.get_contents(FILE_PATH)
        parsed = json.loads(contents.decoded_content.decode("utf-8"))
        if isinstance(parsed, list):
            return parsed
    except Exception:
        pass
    return DEFAULT_HOLDINGS.copy()

def save_holdings_to_github(holdings_list):
    st.session_state.holdings = holdings_list
    try:
        g = Github(st.secrets["GITHUB_TOKEN"])
        repo = g.get_repo(REPO_NAME)
        new_json = json.dumps(holdings_list, indent=2)
        try:
            contents = repo.get_contents(FILE_PATH)
            repo.update_file(
                FILE_PATH,
                "Update portfolio holdings from app",
                new_json,
                contents.sha,
            )
        except Exception:
            repo.create_file(
                FILE_PATH,
                "Create portfolio holdings from app",
                new_json,
            )
    except Exception as e:
        st.error(f"Could not save to GitHub (check REPO_NAME and GITHUB_TOKEN): {e}")

def check_password():
    if st.session_state.get("password_correct", False):
        return True

    st.title("Private Stock & Portfolio Tracker")
    pwd = st.text_input("Enter Password to View App:", type="password")

    if st.button("Unlock App"):
        try:
            secret_pwd = st.secrets["APP_PASSWORD"]
        except Exception:
            secret_pwd = ""

        if secret_pwd and hmac.compare_digest(pwd, secret_pwd):
            st.session_state["password_correct"] = True
            st.rerun()
        else:
            st.error(
                "Incorrect password (or APP_PASSWORD not set in Streamlit Secrets)."
            )
    return False

if not check_password():
    st.stop()

st.title("Live Stock Price & Portfolio Tracker")
if st.button("Lock App"):
    st.session_state["password_correct"] = False
    st.rerun()

# Always load latest shared portfolio from GitHub so anyone with the link sees your exact holdings
st.session_state.holdings = load_holdings_from_github()

def get_live_price(symbol, fallback=0.0):
    try:
        hist = tck.Ticker(symbol).history(period="5d").dropna(subset=["Close"])
        if not hist.empty:
            closes = hist["Close"].tolist()
            latest = float(closes[-1])
            prev = float(closes[-2]) if len(closes) >= 2 else latest
            return latest, prev
    except Exception:
        pass
    return float(fallback), float(fallback)

m_tab1, m_tab2 = st.tabs(["US Markets", "Commodities, Bonds & Crypto"])

with m_tab1:
    cols = st.columns(5)
    us_indices = [
        ("S&P 500", "^GSPC"),
        ("Dow 30", "^DJI"),
        ("Nasdaq", "^IXIC"),
        ("Russell 2000", "^RUT"),
        ("VIX", "^VIX"),
    ]
    for col, (name, sym) in zip(cols, us_indices):
        latest, prev = get_live_price(sym)
        with col:
            with st.container(border=True):
                if latest > 0:
                    change = latest - prev
                    pct = (change / prev) * 100 if prev > 0 else 0.0
                    st.metric(
                        f"{name} ({sym})",
                        f"{latest:,.2f}",
                        f"{change:+,.2f} ({pct:+.2f}%)",
                    )
                else:
                    st.metric(name, "N/A")

with m_tab2:
    cols2 = st.columns(5)
    other_indices = [
        ("Crude Oil", "CL=F"),
        ("Gold", "GC=F"),
        ("10-Yr Bond", "^TNX"),
        ("Bitcoin USD", "BTC-USD"),
        ("US Dollar", "DX-Y.NYB"),
    ]
    for col, (name, sym) in zip(cols2, other_indices):
        latest, prev = get_live_price(sym)
        with col:
            with st.container(border=True):
                if latest > 0:
                    change = latest - prev
                    pct = (change / prev) * 100 if prev > 0 else 0.0
                    st.metric(
                        f"{name} ({sym})",
                        f"{latest:,.2f}",
                        f"{change:+,.2f} ({pct:+.2f}%)",
                    )
                else:
                    st.metric(name, "N/A")

st.divider()

st.header("Stock Research & Forecast")

col1, col2, col3 = st.columns(3)
ticker_symbol = (
    col1.text_input(
        "Enter a Stock Ticker (e.g., TSLA, AAPL, MSFT):", value="TSLA"
    )
    .upper()
    .strip()
)
timeframe = col2.selectbox(
    "Select Date Range:",
    ["1 Day", "5 Days", "1 Month", "6 Months", "1 Year", "5 Years", "Max"],
    index=4,
)
selected_indicators = col3.multiselect(
    "Chart Indicators:",
    ["20-Period SMA", "50-Period SMA", "20-Period EMA", "Bollinger Bands"],
    default=["20-Period SMA"],
)

period_map = {
    "1 Day": ("1d", "5m"),
    "5 Days": ("5d", "30m"),
    "1 Month": ("1mo", "1d"),
    "6 Months": ("6mo", "1d"),
    "1 Year": ("1y", "1d"),
    "5 Years": ("5y", "1wk"),
    "Max": ("max", "1mo"),
}
selected_period, selected_interval = period_map[timeframe]

if ticker_symbol:
    stock = tck.Ticker(ticker_symbol)
    history_data = stock.history(
        period=selected_period, interval=selected_interval
    ).dropna(subset=["Close"])

    if not history_data.empty:
        close_list = history_data["Close"].tolist()
        price = float(close_list[-1])
        first_price = float(next(iter(close_list)))
        period_change = price - first_price
        period_pct = (period_change / first_price) * 100

        st.metric(
            f"Current {ticker_symbol} Stock Price ({timeframe} Change)",
            "$" + f"{price:,.2f}",
            f"{period_change:+,.2f} ({period_pct:+.2f}%)",
        )

        chart_col, news_col = st.columns(2)

        with chart_col:
            st.subheader(f"{ticker_symbol} - {timeframe} Price Chart")
            chart_df = history_data[["Close"]].copy()
            if "20-Period SMA" in selected_indicators:
                chart_df["SMA 20"] = history_data["Close"].rolling(window=20).mean()
            if "50-Period SMA" in selected_indicators:
                chart_df["SMA 50"] = history_data["Close"].rolling(window=50).mean()
            if "20-Period EMA" in selected_indicators:
                chart_df["EMA 20"] = (
                    history_data["Close"].ewm(span=20, adjust=False).mean()
                )
            if "Bollinger Bands" in selected_indicators:
                sma20 = history_data["Close"].rolling(window=20).mean()
                std20 = history_data["Close"].rolling(window=20).std()
                chart_df["Upper Band"] = sma20 + (std20 * 2)
                chart_df["Lower Band"] = sma20 - (std20 * 2)
            st.line_chart(chart_df, height=450)
        with news_col:
            st.subheader(f"Why {ticker_symbol} Is Moving & Latest News")
            info = stock.info
            company_name = info.get("longName", ticker_symbol)
            sector = info.get("sector", "N/A")
            summary = info.get(
                "longBusinessSummary", "No company overview available."
            )
            with st.expander(f"About {company_name} ({sector})", expanded=False):
                st.write(summary)

            news_items = stock.news
            if news_items:
                with st.container(height=390, border=True):
                    for item in news_items[:8]:
                        content = item.get("content", item)
                        title = content.get("title", "Headline unavailable")
                        summary_text = content.get("summary", "")
                        provider = content.get("provider", {})
                        publisher = (
                            provider.get("displayName")
                            if isinstance(provider, dict)
                            else content.get("publisher", "Yahoo Finance")
                        )
                        canonical = content.get("canonicalUrl", {})
                        link = (
                            canonical.get("url")
                            if isinstance(canonical, dict)
                            else content.get("link", "#")
                        )

                        st.markdown(f"**[{title}]({link})**")
                        st.caption(f"Source: {publisher}")
                        if summary_text:
                            st.write(
                                summary_text[:180]
                                + ("..." if len(summary_text) > 180 else "")
                            )
                        st.divider()
            else:
                st.info(
                    f"No recent Yahoo Finance news articles found for {ticker_symbol}."
                )

        st.subheader(
            f"Wall Street Forecast & 12-Month Price Targets ({ticker_symbol})"
        )
        with st.container(border=True):
            target_low = info.get("targetLowPrice")
            target_mean = info.get("targetMeanPrice")
            target_high = info.get("targetHighPrice")
            rec_key = info.get("recommendationKey", "N/A")
            num_analysts = info.get("numberOfAnalystOpinions")

            if target_mean:
                f_col1, f_col2, f_col3, f_col4 = st.columns(4)
                rating_label = (
                    rec_key.replace("_", " ").upper()
                    if isinstance(rec_key, str)
                    else "N/A"
                )
                analyst_note = (
                    f"Based on {num_analysts} analysts"
                    if num_analysts
                    else "Analyst consensus"
                )
                f_col1.metric(
                    "Analyst Rating", rating_label, analyst_note, delta_color="off"
                )
                f_col2.metric(
                    "Low Target (12M)",
                    "$" + f"{target_low:,.2f}",
                    f"{((target_low - price) / price) * 100:+.2f}% vs. current",
                )
                f_col3.metric(
                    "Average Target (12M)",
                    "$" + f"{target_mean:,.2f}",
                    f"{((target_mean - price) / price) * 100:+.2f}% vs. current",
                )
                f_col4.metric(
                    "High Target (12M)",
                    "$" + f"{target_high:,.2f}",
                    f"{((target_high - price) / price) * 100:+.2f}% vs. current",
                )
            else:
                st.info(
                    f"Wall Street analyst price targets are not available for {ticker_symbol}."
                )

        st.subheader(f"{ticker_symbol} - {timeframe} Price History")
        st.dataframe(
            history_data[["Open", "High", "Low", "Close", "Volume"]].iloc[::-1]
        )
    else:
        st.error(f"Could not find stock data for '{ticker_symbol}'.")

st.divider()

st.header("My Portfolio")

def sync_portfolio_edits():
    editor_state = st.session_state.get("portfolio_editor", {})
    edited_rows = editor_state.get("edited_rows", {})
    deleted_rows = set(editor_state.get("deleted_rows", list()))

    updated_holdings = list()
    for idx, item in enumerate(st.session_state.holdings):
        if idx in deleted_rows:
            continue
        new_item = item.copy()
        if idx in edited_rows:
            changes = edited_rows[idx]
            if "Shares" in changes and changes["Shares"] is not None:
                new_item["Shares"] = float(changes["Shares"])
            if (
                "Buy Price (USD)" in changes
                and changes["Buy Price (USD)"] is not None
            ):
                new_item["Buy Price"] = float(changes["Buy Price (USD)"])
        if new_item["Shares"] > 0:
            updated_holdings.append(new_item)

    save_holdings_to_github(updated_holdings)

rows = list()
total_value = 0.0
total_cost = 0.0
total_day_change = 0.0

for item in st.session_state.holdings:
    sym = item["Ticker"]
    sh = float(item["Shares"])
    bp = float(item["Buy Price"])
    curr, prev = get_live_price(sym, fallback=bp)
    val = sh * curr
    cost = sh * bp
    day_chg = sh * (curr - prev)
    total_value += val
    total_cost += cost
    total_day_change += day_chg
    rows.append({
        "Ticker": sym,
        "Shares": sh,
        "Buy Price (USD)": round(bp, 2),
        "Current Price (USD)": round(curr, 2),
        "Total Value (USD)": round(val, 2),
        "Profit / Loss (USD)": round(val - cost, 2),
        "Return (%)": round(((curr - bp) / bp) * 100, 2) if bp > 0 else 0.0,
    })

with st.container(border=True):
    st.subheader("Portfolio Summary Keycard")
    k1, k2, k3 = st.columns(3)
    k1.metric(
        "Total Portfolio Value",
        "$" + f"{total_value:,.2f}",
        f"{total_day_change:+,.2f} Today",
    )
    k2.metric(
        "Total Invested Cost",
        "$" + f"{total_cost:,.2f}",
        f"{len(rows)} Holdings",
        delta_color="off",
    )
    k3.metric("Total Profit / Loss", "$" + f"{total_value - total_cost:+,.2f}")

st.subheader("Add a New Stock to Portfolio")
c1, c2, c3, c4 = st.columns(4, vertical_alignment="bottom")
new_sym = (
    c1.text_input("Stock Ticker (e.g., NVDA)", key="add_ticker_box")
    .upper()
    .strip()
)
new_sh = c2.number_input(
    "Quantity (Shares)", min_value=0.01, value=1.0, step=1.0, key="add_shares_box"
)
new_bp = c3.number_input(
    "Buy Price (USD)", min_value=0.0, value=100.0, step=1.0, key="add_price_box"
)

if c4.button("Add Stock", key="add_stock_btn", use_container_width=True):
    if new_sym:
        updated = [item.copy() for item in st.session_state.holdings]
        existing = next(
            (item for item in updated if item["Ticker"] == new_sym),
            None,
        )
        if existing:
            total_sh = existing["Shares"] + new_sh
            existing["Buy Price"] = (
                (existing["Shares"] * existing["Buy Price"]) + (new_sh * new_bp)
            ) / total_sh
            existing["Shares"] = total_sh
        else:
            updated.append(
                {"Ticker": new_sym, "Shares": new_sh, "Buy Price": new_bp}
            )
        save_holdings_to_github(updated)
        st.rerun()
    else:
        st.error("Please enter a valid ticker symbol.")

st.subheader("Current Holdings (Double-Click Shares or Buy Price to Edit)")
if rows:
    portfolio_df = pd.DataFrame(rows)
    st.data_editor(
        portfolio_df,
        use_container_width=True,
        hide_index=True,
        num_rows="dynamic",
        key="portfolio_editor",
        on_change=sync_portfolio_edits,
        disabled=[
            "Ticker",
            "Current Price (USD)",
            "Total Value (USD)",
            "Profit / Loss (USD)",
            "Return (%)",
        ],
        column_config={
            "Shares": st.column_config.NumberColumn(
                "Shares", min_value=0.01, step=0.1, required=True
            ),
            "Buy Price (USD)": st.column_config.NumberColumn(
                "Buy Price (USD)", min_value=0.0, format="$%.2f", required=True
            ),
            "Current Price (USD)": st.column_config.NumberColumn(format="$%.2f"),
            "Total Value (USD)": st.column_config.NumberColumn(format="$%.2f"),
            "Profit / Loss (USD)": st.column_config.NumberColumn(format="$%+.2f"),
            "Return (%)": st.column_config.NumberColumn(format="%+.2f%%"),
        },
    )

    r_col1, r_col2 = st.columns([3, 1], vertical_alignment="bottom")
    remove_sym = r_col1.selectbox(
        "Select Stock Ticker to Remove",
        options=[""] + [r["Ticker"] for r in rows],
        key="remove_ticker_select",
    )
    if r_col2.button(
        "Remove Stock", key="remove_stock_btn", use_container_width=True
    ):
        if remove_sym:
            updated = [
                item
                for item in st.session_state.holdings
                if item["Ticker"] != remove_sym
            ]
            save_holdings_to_github(updated)
            st.rerun()
        else:
            st.warning("Please select a ticker to remove.")
else:
    st.info("Your portfolio is currently empty.")
