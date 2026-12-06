"""
Stage 3: firm x event table: market-adjusted stock reactions around each policy event.

Reads:  data/raw/stocks_daily.csv, data/raw/market_daily.csv (from 01_get_data.py),
        data/raw/sre_decisions.csv, data/raw/other_rfs_events.csv
Writes: data/processed/event_reactions.csv   one row per firm and event
        data/processed/event_level_car.csv   one row per event (firms averaged)

Only HAND-DATED announcement days are used here. The Federal Register publication date is often days or weeks
after the announcement, which is too late for a stock-return study.

Origin: drafted with Claude (Anthropic); reviewed by the author
"""
import pandas as pd
from code.helpers import PROCESSED, load_events, load_stocks, load_market, event_reactions, event_level_summary

WINDOW = (0, 1)   # announcement day and the next trading day

PROCESSED.mkdir(parents=True, exist_ok=True)

px = load_stocks()
mkt = load_market()
events = load_events()

shared = events["date"][events["date"].duplicated(keep=False)].dt.date.unique().tolist()
if shared:
    print("NOTE: several events share a date, so they share the same stock reactions:", shared)

react = event_reactions(px, mkt, events["date"], window=WINDOW)
out = react.merge(events, left_on="event_date", right_on="date", how="left").drop(columns="date")
out = out[["event_date", "kind", "label", "grant_rate", "firm", "car"]].sort_values(["event_date", "firm"])
out.to_csv(PROCESSED / "event_reactions.csv", index=False)

by_event, by_kind = event_level_summary(out)
by_event.to_csv(PROCESSED / "event_level_car.csv", index=False)

print(f"Stocks: {px.shape[1]} firms, {px.index.min().date()} to {px.index.max().date()}")
print(f"Events in the lists: {len(events)} | with stock data: {out['event_date'].nunique()}")
print(f"Firm-event reactions: {len(out)}  (these rows are NOT independent: firms react to the same news)")
print("\nReactions per firm (a firm that is short here started trading late):")
print(out.groupby("firm").size().sort_values().to_string())
print("\nBy kind of event, counting each EVENT once (t-test with events - 1 degrees of freedom):")
print(by_kind.round(4).to_string(index=False))
