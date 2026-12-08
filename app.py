import streamlit as st
import pandas as pd
from datetime import date, timedelta
from upstox_data import fetch_history
from backtest import run_backtest, monthly_summary, yearly_summary

st.set_page_config(page_title="JMC GODREJPROP 9:40 Backtester", page_icon="📈", layout="wide")
st.title("JMC GODREJPROP 9:40 Breakout Backtester")
st.caption("Historical 5-minute NSE data • Upstox API V3 • Long/short intraday • Research tool only")

with st.sidebar:
    st.header("Upstox connection")
    try:
        saved_token = st.secrets.get("UPSTOX_ACCESS_TOKEN", "")
    except Exception:
        saved_token = ""
    token = st.text_input("Upstox access token", value=saved_token, type="password", help="Paste your current access token. It is used only for this app session.")
    instrument_key = st.text_input("Instrument key", value="NSE_EQ|INE484J01027",
        help="Default GODREJPROP NSE equity key. Verify against the current Upstox instrument master if the API rejects it.")
    st.header("Backtest period")
    default_start = date(2022, 1, 1)
    start_date = st.date_input("From", value=default_start, min_value=date(2022,1,1))
    end_date = st.date_input("To", value=date.today())
    st.caption("Upstox V3 minute history is documented from January 2022. The app therefore cannot produce a full five years if the requested period starts before then.")
    st.header("Position sizing")
    capital = st.number_input("Starting capital (₹)", min_value=1000, value=100000, step=10000)
    sizing = st.selectbox("Quantity method", ["Use full capital (cash equity, no leverage)", "Fixed quantity"])
    fixed_qty = 1
    if sizing == "Fixed quantity":
        fixed_qty = st.number_input("Shares per trade", min_value=1, value=1, step=1)
    st.header("Trading costs (editable estimates)")
    brokerage = st.number_input("Brokerage per order (₹)", min_value=0.0, value=20.0, step=5.0)
    slippage_pct = st.number_input("Slippage per side (%)", min_value=0.0, value=0.05, step=0.01, format="%.2f")
    other_cost_pct = st.number_input("Other charges per side (% of turnover)", min_value=0.0, value=0.03, step=0.01, format="%.2f")
    run = st.button("Fetch data & run backtest", type="primary", use_container_width=True)

st.info(
    "**Rule interpretation:** The 9:40–9:45 candle defines the range. Entries are evaluated from 9:45 onward. "
    "Only the first breakout is eligible each day. Exit is the 15:10–15:15 candle close (the 3:15 PM close). "
    "If a 5-minute candle touches both breakout boundaries before the sequence can be known, that day is marked ambiguous and skipped."
)

if run:
    if not token.strip():
        st.error("Enter your Upstox access token in the sidebar.")
        st.stop()
    if start_date > end_date:
        st.error("Start date must be on or before end date.")
        st.stop()
    if start_date < date(2022,1,1):
        st.error("Upstox V3 5-minute historical data availability starts January 2022. Choose 1 January 2022 or later.")
        st.stop()
    progress = st.progress(0, text="Connecting to Upstox…")
    try:
        candles = fetch_history(
            token=token.strip(),
            instrument_key=instrument_key.strip(),
            start_date=start_date,
            end_date=end_date,
            progress_callback=lambda p, msg: progress.progress(p, text=msg)
        )
        if candles.empty:
            st.error("Upstox returned no candles for this date range. Check the instrument key, token permissions and dates.")
            st.stop()
        progress.progress(1.0, text="Running strategy…")
        trades, daily = run_backtest(
            candles=candles,
            starting_capital=float(capital),
            sizing=sizing,
            fixed_qty=int(fixed_qty),
            brokerage_per_order=float(brokerage),
            slippage_pct=float(slippage_pct),
            other_cost_pct=float(other_cost_pct),
        )
    except Exception as exc:
        st.exception(exc)
        st.stop()

    st.session_state["candles"] = candles
    st.session_state["trades"] = trades
    st.session_state["daily"] = daily
    st.session_state["params"] = {
        "start": str(start_date), "end": str(end_date), "capital": capital,
        "sizing": sizing, "fixed_qty": fixed_qty, "instrument_key": instrument_key
    }

if "trades" in st.session_state:
    trades = st.session_state["trades"]
    daily = st.session_state["daily"]
    candles = st.session_state["candles"]
    st.success(f"Loaded {len(candles):,} five-minute candles. Backtest completed.")
    if trades.empty:
        st.warning("No eligible trades were generated. Check the data and strategy timing.")
    else:
        net = trades["net_pnl"].sum()
        wins = int((trades["net_pnl"] > 0).sum())
        losses = int((trades["net_pnl"] < 0).sum())
        win_rate = wins / len(trades) * 100
        gross_profit = trades.loc[trades.net_pnl > 0, "net_pnl"].sum()
        gross_loss = trades.loc[trades.net_pnl < 0, "net_pnl"].sum()
        c1,c2,c3,c4,c5 = st.columns(5)
        c1.metric("Net P&L", f"₹{net:,.0f}")
        c2.metric("Trades", f"{len(trades):,}")
        c3.metric("Win rate", f"{win_rate:.1f}%")
        c4.metric("Profit factor", f"{(gross_profit/abs(gross_loss)):.2f}" if gross_loss else "—")
        c5.metric("Max drawdown", f"₹{trades['equity'].cummax().sub(trades['equity']).max():,.0f}")

        monthly = monthly_summary(trades)
        yearly = yearly_summary(trades)
        tab1,tab2,tab3,tab4 = st.tabs(["Monthly results", "Yearly results", "Trade log", "Data & methodology"])
        with tab1:
            st.subheader("Month-wise performance")
            st.dataframe(monthly, use_container_width=True, hide_index=True)
            st.bar_chart(monthly.set_index("month")["net_pnl"])
            st.download_button("Download monthly CSV", monthly.to_csv(index=False).encode("utf-8"), "godrejprop_monthly_results.csv", "text/csv")
        with tab2:
            st.subheader("Year-wise performance")
            st.dataframe(yearly, use_container_width=True, hide_index=True)
            st.download_button("Download yearly CSV", yearly.to_csv(index=False).encode("utf-8"), "godrejprop_yearly_results.csv", "text/csv")
        with tab3:
            st.dataframe(trades, use_container_width=True, hide_index=True)
            st.download_button("Download trade log CSV", trades.to_csv(index=False).encode("utf-8"), "godrejprop_trade_log.csv", "text/csv")
            csv_daily = daily.to_csv(index=False).encode("utf-8")
            st.download_button("Download daily audit CSV", csv_daily, "godrejprop_daily_audit.csv", "text/csv")
        with tab4:
            st.write("**Data coverage:**", candles.index.min(), "to", candles.index.max())
            st.write("**Instrument:**", st.session_state["params"]["instrument_key"])
            st.write("**Settings:**", st.session_state["params"])
            st.markdown("""
            - Reference candle timestamp: 09:40 IST (09:40–09:45).
            - Signal search begins at 09:45 IST.
            - Long: first candle with high above reference high; short: first candle with low below reference low.
            - If both range edges are crossed in the same 5-minute candle, trade is skipped as ambiguous.
            - If the entry candle also touches the stop, trade is skipped as ambiguous (5-minute OHLC cannot reveal tick order).
            - Stop-loss is checked on subsequent candles. If a candle touches the stop, stop exit is assumed at the stop price.
            - Time exit uses the close of the candle timestamped 15:10 (the 15:10–15:15 bar).
            - One trade maximum per trading day. No re-entry.
            - P&L is calculated for cash equity, long and short, with editable estimated charges/slippage. Actual taxes and broker charges may differ.
            """)
else:
    st.markdown("### Ready to run")
    st.write("1. Add your Upstox access token in the sidebar.")
    st.write("2. Keep the instrument key as shown, or replace it with the verified GODREJPROP key from Upstox.")
    st.write("3. Select the date range and starting capital.")
    st.write("4. Click **Fetch data & run backtest**.")
    st.caption("No actual backtest result is shown until the app successfully downloads historical candles from your Upstox account.")
