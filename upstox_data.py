import time
import requests
import pandas as pd
from datetime import timedelta

BASE = "https://api.upstox.com/v3/historical-candle"

def _chunks(start, end, days=28):
    cur = start
    while cur <= end:
        nxt = min(cur + timedelta(days=days-1), end)
        yield cur, nxt
        cur = nxt + timedelta(days=1)

def fetch_history(token, instrument_key, start_date, end_date, progress_callback=None):
    """Fetch 5-minute candles from Upstox Historical Candle V3 in <1-month chunks."""
    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
    }
    all_rows = []
    chunks = list(_chunks(start_date, end_date, 28))
    for i, (chunk_start, chunk_end) in enumerate(chunks, start=1):
        url = (
            f"{BASE}/{requests.utils.quote(instrument_key, safe='')}"
            f"/minutes/5/{chunk_end.isoformat()}/{chunk_start.isoformat()}"
        )
        response = requests.get(url, headers=headers, timeout=45)
        if response.status_code != 200:
            try:
                detail = response.json()
            except Exception:
                detail = response.text[:500]
            raise RuntimeError(f"Upstox API error {response.status_code}: {detail}")
        payload = response.json()
        candles = payload.get("data", {}).get("candles", [])
        all_rows.extend(candles)
        if progress_callback:
            progress_callback(i / len(chunks), f"Downloading chunk {i}/{len(chunks)}…")
        time.sleep(0.08)

    if not all_rows:
        return pd.DataFrame(columns=["open","high","low","close","volume"])

    df = pd.DataFrame(all_rows, columns=["timestamp","open","high","low","close","volume","oi"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.tz_convert("Asia/Kolkata")
    df = df.drop_duplicates(subset=["timestamp"]).set_index("timestamp").sort_index()
    for col in ["open","high","low","close","volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["open","high","low","close"])
    df = df[(df.index.date >= start_date) & (df.index.date <= end_date)]
    # Retain regular NSE session bars only.
    df = df.between_time("09:15", "15:25")
    return df[["open","high","low","close","volume"]]
