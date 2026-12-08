import pandas as pd
import math

def _trade_cost(turnover, brokerage, slippage_pct, other_cost_pct):
    # Estimated cost per side. Brokerage is charged per order.
    return (turnover * (slippage_pct / 100.0)) + (turnover * (other_cost_pct / 100.0)) + brokerage

def run_backtest(candles, starting_capital=100000, sizing="Use full capital (cash equity, no leverage)",
                 fixed_qty=1, brokerage_per_order=20, slippage_pct=0.05, other_cost_pct=0.03):
    if candles.empty:
        return pd.DataFrame(), pd.DataFrame()

    df = candles.copy()
    df["trade_date"] = df.index.date
    trades = []
    daily_audit = []

    for day, day_df in df.groupby("trade_date", sort=True):
        day_df = day_df.sort_index()
        ref = day_df[(day_df.index.hour == 9) & (day_df.index.minute == 40)]
        exit_bar = day_df[(day_df.index.hour == 15) & (day_df.index.minute == 10)]
        if ref.empty or exit_bar.empty:
            daily_audit.append({"date": str(day), "status": "missing_reference_or_exit_bar"})
            continue

        ref_bar = ref.iloc[0]
        ref_high, ref_low = float(ref_bar.high), float(ref_bar.low)
        scan = day_df[(day_df.index.hour * 60 + day_df.index.minute >= 9*60+45) &
                      (day_df.index.hour * 60 + day_df.index.minute < 15*60+10)]
        direction = None
        entry_time = None
        entry_price = None
        status = "no_breakout"
        ambiguous = False

        for ts, bar in scan.iterrows():
            up = float(bar.high) > ref_high
            down = float(bar.low) < ref_low
            if up and down:
                status = "ambiguous_both_sides_same_bar"
                ambiguous = True
                break
            if up:
                direction, entry_time = "LONG", ts
                entry_price = max(ref_high, float(bar.open))  # conservative for an opening gap
                if float(bar.low) <= ref_low:
                    status = "ambiguous_entry_and_stop_same_bar"
                    ambiguous = True
                break
            if down:
                direction, entry_time = "SHORT", ts
                entry_price = min(ref_low, float(bar.open))  # conservative for an opening gap
                if float(bar.high) >= ref_high:
                    status = "ambiguous_entry_and_stop_same_bar"
                    ambiguous = True
                break

        if ambiguous:
            daily_audit.append({"date": str(day), "status": status, "ref_high": ref_high, "ref_low": ref_low})
            continue
        if direction is None:
            daily_audit.append({"date": str(day), "status": status, "ref_high": ref_high, "ref_low": ref_low})
            continue

        stop_price = ref_low if direction == "LONG" else ref_high
        later = day_df[(day_df.index > entry_time) & (day_df.index <= exit_bar.index[0])]
        exit_time = exit_bar.index[0]
        exit_price = float(exit_bar.iloc[0].close)
        exit_reason = "time_exit_15:15"

        for ts, bar in later.iterrows():
            stop_hit = float(bar.low) <= stop_price if direction == "LONG" else float(bar.high) >= stop_price
            if stop_hit:
                exit_time = ts
                exit_price = stop_price
                exit_reason = "stop_loss"
                break

        if sizing.startswith("Use full capital"):
            qty = math.floor(starting_capital / entry_price)
        else:
            qty = int(fixed_qty)
        if qty <= 0:
            daily_audit.append({"date": str(day), "status": "insufficient_capital_for_one_share",
                                "entry_price": entry_price})
            continue

        gross = (exit_price - entry_price) * qty if direction == "LONG" else (entry_price - exit_price) * qty
        entry_turnover = entry_price * qty
        exit_turnover = exit_price * qty
        costs = (_trade_cost(entry_turnover, brokerage_per_order, slippage_pct, other_cost_pct) +
                 _trade_cost(exit_turnover, brokerage_per_order, slippage_pct, other_cost_pct))
        net = gross - costs

        trades.append({
            "date": str(day), "direction": direction, "entry_time": entry_time.strftime("%H:%M"),
            "entry_price": round(entry_price, 2), "stop_loss": round(stop_price, 2),
            "exit_time": exit_time.strftime("%H:%M"), "exit_price": round(exit_price, 2),
            "exit_reason": exit_reason, "quantity": qty, "gross_pnl": round(gross, 2),
            "estimated_costs": round(costs, 2), "net_pnl": round(net, 2),
        })
        daily_audit.append({"date": str(day), "status": "trade_taken", "direction": direction,
                            "ref_high": ref_high, "ref_low": ref_low, "entry_time": entry_time.strftime("%H:%M"),
                            "exit_reason": exit_reason})

    trade_df = pd.DataFrame(trades)
    if not trade_df.empty:
        trade_df["date"] = pd.to_datetime(trade_df["date"])
        trade_df = trade_df.sort_values(["date"]).reset_index(drop=True)
        trade_df["equity"] = starting_capital + trade_df["net_pnl"].cumsum()
        trade_df["month"] = trade_df["date"].dt.to_period("M").astype(str)
        trade_df["year"] = trade_df["date"].dt.year
    return trade_df, pd.DataFrame(daily_audit)

def _aggregate(trades, key):
    if trades.empty:
        return pd.DataFrame(columns=[key, "trades", "wins", "losses", "win_rate_pct", "gross_profit", "gross_loss", "net_pnl"])
    rows = []
    for label, group in trades.groupby(key, sort=True):
        wins = int((group.net_pnl > 0).sum())
        losses = int((group.net_pnl < 0).sum())
        gp = float(group.loc[group.net_pnl > 0, "net_pnl"].sum())
        gl = float(group.loc[group.net_pnl < 0, "net_pnl"].sum())
        rows.append({key: str(label), "trades": len(group), "wins": wins, "losses": losses,
                     "win_rate_pct": round(wins / len(group) * 100, 2),
                     "gross_profit": round(gp, 2), "gross_loss": round(gl, 2),
                     "net_pnl": round(float(group.net_pnl.sum()), 2)})
    return pd.DataFrame(rows)

def monthly_summary(trades):
    return _aggregate(trades, "month")

def yearly_summary(trades):
    return _aggregate(trades, "year")
