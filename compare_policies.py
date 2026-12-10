# Compares three ways to set the reorder point on all 500 store-item pairs in 2017:
# static, last 28 days, and Holt-Winters.
# Run from the project folder: python compare_policies.py
# The first run trains over 50,000 models (about 35 minutes), then saves the
# forecasts in data/ so the next runs are quick.
import os
import warnings
from concurrent.futures import ProcessPoolExecutor

import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

FORECAST_FILE = "data/holt_winters_forecasts.pkl"
DAY = pd.Timedelta(days=1)
WEEKS = list(pd.date_range("2016-01-01", "2016-12-31", freq="7D")) + \
        list(pd.date_range("2017-01-01", "2017-12-31", freq="7D"))


def forecast_pair(args):
    """Every week, train on the past only and forecast the next 10 days."""
    (store, item), series = args
    warnings.simplefilter("ignore")
    rows = []
    for start in WEEKS:
        past = series.loc["2015":start - DAY].asfreq("D")
        model = ExponentialSmoothing(past, trend="add", seasonal="add", seasonal_periods=7).fit()
        for step, (date, value) in enumerate(model.forecast(10).items(), 1):
            rows.append((store, item, start, date, step, value))
    return rows


def simulate(demand, reorder_points, order_size):
    """One year of ordering for one pair, same rules as in the notebook."""
    stock = order_size
    truck_day = None
    stockout_days = 0
    total = 0
    for day in range(len(demand)):
        if demand[day] > stock:
            stockout_days += 1
        stock = max(stock - demand[day], 0)
        if day == truck_day:
            stock += order_size
            truck_day = None
        if stock <= reorder_points[day] and truck_day is None:
            truck_day = day + 3
        total += stock
    return stockout_days, total / len(demand)


def main():
    df = pd.read_csv("data/train.csv", parse_dates=["date"])
    sales = df.pivot(index="date", columns=["store", "item"], values="sales")
    pairs = sales.columns
    actual = sales.loc["2017"]
    avg_2016 = sales.loc["2016"].mean()
    avg_28 = sales.rolling(28).mean().loc["2017"]
    ma4 = (sales.shift(7) + sales.shift(14) + sales.shift(21) + sales.shift(28)) / 4

    if not os.path.exists(FORECAST_FILE):
        rows = []
        with ProcessPoolExecutor(max(1, os.cpu_count() // 2)) as pool:
            for result in pool.map(forecast_pair, [(p, sales[p]) for p in pairs]):
                rows += result
        pd.DataFrame(rows, columns=["store", "item", "start", "date", "h", "forecast"]).to_pickle(FORECAST_FILE)
    forecasts = pd.read_pickle(FORECAST_FILE)

    # 1. Forecast error in 2017
    week = forecasts[(forecasts.h <= 7) & (forecasts.start >= "2017-01-01") & (forecasts.date <= "2017-12-31")]
    hw = week.pivot(index="date", columns=["store", "item"], values="forecast")[pairs]
    mae_ma4 = (actual - ma4.loc["2017"]).abs().mean()
    mae_hw = (actual - hw).abs().mean()
    print(f"Forecast error: 4-week average {mae_ma4.mean():.2f}, Holt-Winters {mae_hw.mean():.2f},",
          f"Holt-Winters better on {(mae_hw < mae_ma4).sum()} of {len(pairs)}\n")

    # 2. Stock simulation
    by_week = forecasts.pivot(index=["start", "date"], columns=["store", "item"], values="forecast")[pairs]

    def expected_hw(evenings, days):
        """Forecast for the next days, using the newest model that had not seen them."""
        rows = []
        for evening in evenings:
            start = max(w for w in WEEKS if w <= evening + DAY)
            rows.append(by_week.loc[start].loc[evening + DAY:evening + days * DAY].sum())
        return pd.DataFrame(rows, index=evenings)[pairs]

    def report(name, days, expected, safety):
        results = [simulate(actual[p].values, (expected[p] + safety[p]).values, round(7 * avg_2016[p])) for p in pairs]
        out = sum(r[0] for r in results) / len(pairs)
        stock = sum(r[1] for r in results) / len(pairs)
        print(f"{name:18} covers {days} days: {out:5.1f} stockout days, {stock:6.1f} average stock")

    fixed = pd.DataFrame(1.0, index=actual.index, columns=pairs) * avg_2016
    for days in (3, 4):
        # safety stock: the miss that covers 95% of all 3- or 4-day periods in 2016
        safety = (sales - ma4).rolling(days).sum().loc["2016"].quantile(0.95)
        next_days = sales.rolling(days).sum().shift(-days)
        evenings = pd.date_range("2016-01-01", pd.Timestamp("2016-12-31") - days * DAY)
        safety_hw = (next_days.loc[evenings] - expected_hw(evenings, days)).quantile(0.95)
        report("Static", days, days * fixed, safety)
        report("Last 28 days", days, days * avg_28, safety)
        report("Holt-Winters", days, expected_hw(actual.index, days), safety_hw)
        if days == 3:
            # what if the next 3 days were known exactly? (28-day average for the last 3 evenings)
            perfect = next_days.loc["2017"].fillna(days * avg_28)
            report("Perfect forecast", days, perfect, safety_hw)


if __name__ == "__main__":
    main()