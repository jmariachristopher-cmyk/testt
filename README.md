# JMC GODREJPROP 9:40 Breakout Backtester

A Streamlit app for backtesting a 5-minute intraday breakout strategy on GODREJPROP using Upstox Historical Candle API V3.

## Strategy rules implemented

- NSE cash equity, GODREJPROP instrument key default: `NSE_EQ|INE484J01027` (verify in Upstox instrument master if rejected).
- 5-minute candles.
- Reference candle is the bar timestamped 09:40 IST, covering 09:40–09:45.
- Breakout scanning starts at 09:45.
- Long on first bar whose high is above reference high.
- Short on first bar whose low is below reference low.
- Only one trade per day; first breakout only.
- Long stop = reference low; short stop = reference high.
- No fixed target.
- Time exit = close of bar timestamped 15:10 IST, covering 15:10–15:15.
- If both range edges are crossed in one 5-minute candle, that day is skipped as ambiguous.
- If the entry candle also reaches the stop, that day is skipped as ambiguous because 5-minute OHLC cannot determine the intrabar sequence.

## Data availability

Upstox Historical Candle API V3 documents minute data from January 2022 and limits requests for intervals from 1 to 15 minutes to one month per request. This app fetches 28-day chunks. Therefore a full rolling five years may not be available from Upstox; the actual test begins no earlier than 2022-01-01.

Official documentation: https://upstox.com/developer/api-documentation/v3/get-historical-candle-data/

## Run locally on Windows

1. Install Python 3.10 or newer.
2. Extract this ZIP.
3. Open Command Prompt in the extracted folder.
4. Run:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

5. Open the local Streamlit URL shown in the terminal.
6. Paste your current Upstox access token in the sidebar and run the backtest.

## Publish to GitHub

1. Create a new **private** GitHub repository.
2. Upload all files/folders from this project. Do not upload a real access token.
3. Confirm `.streamlit/secrets.toml` is not uploaded (only the `.example` file is included).

## Deploy on Streamlit Community Cloud

1. Sign in at https://share.streamlit.io/
2. Select **New app**, choose your repository, branch, and `app.py`.
3. Deploy.
4. Enter your Upstox access token in the app sidebar. The app uses it only for the current session.

For deployment, you may add `UPSTOX_ACCESS_TOKEN = "your_token"` in Streamlit app Secrets. The app reads this secret automatically. Never put credentials in GitHub source code.

## Backtest assumptions and limitations

- Entries are simulated at the breakout level, or at the candle open if the candle gaps beyond the level.
- Stop exits are simulated at the stop price; real execution may be worse due to gaps/slippage.
- If the stop is touched on the entry candle, the day is skipped as ambiguous.
- If both breakout levels are touched in one candle, the day is skipped as ambiguous.
- Charges are estimates entered by the user. They are not a broker-generated tax statement.
- Default quantity mode uses the full starting capital for each trade without leverage. This is a simplified fixed-capital sizing model, not compounding. Fixed quantity is also available.
- The equity curve is starting capital plus cumulative trade P&L.
- Results are historical simulation, not a guarantee of future performance.
