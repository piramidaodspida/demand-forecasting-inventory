# Demand forecasting and inventory simulation

I took five years of daily sales from 10 stores and 50 items (913,000 rows) and tried to answer two questions every store has: when to reorder, and how much extra stock to keep. I built a simple forecast, used its errors to set the safety stock, and then simulated all of 2017 day by day for each of the 500 store-item pairs.

## Results

| Step | Baseline | My version | Change |
|---|---|---|---|
| Forecast error (MAE, units per day) | 8.84, same day last week | 7.73, average of the last 4 same weekdays | 12.6% lower |
| Stockout days per year | 38.2, static reorder point | 26.1, dynamic reorder point | 32% fewer |
| Average stock (units) | 231.7, static | 234.0, dynamic | about 1% more |

These are averages over the 500 pairs in 2017. The dynamic reorder point had fewer stockout days on 495 of them. I later got the stockouts down to about 1 day a year, at the price of about 25% more stock (see "Does a better forecast help?").

## What the data looks like

Sales go up every year and peak in July. Within a week they climb from Monday to Sunday, and Sundays sell about 50% more than Mondays.

![Total sales per month](images/monthly_sales.png)

![Average sales by weekday](images/weekday.png)

## How it works

1. The forecast for a day is the average of the same weekday over the last 4 weeks. I compared it with the simplest rule I could think of, copying last week.
2. For the safety stock, I checked how far demand went above the forecast over every 3-day period in 2016 and took the level that covers 95% of them. Each pair gets its own number.
3. The reorder point is the demand I expect during the 3-day delivery, plus the safety stock. The static version uses the 2016 average and stays the same all year. The dynamic version uses the last 28 days and is updated every day.
4. The simulation goes through 2017 one day at a time. It sells, receives deliveries, and orders when the stock drops to the reorder point.

I set the safety stocks and order sizes on 2016 only and tested them on 2017, so the simulation never uses sales it couldn't have known yet.

![Average stockout days per month, 500 pairs](images/stockouts_500_pairs.png)

The static version runs out mostly from May to August, when the items sell more than their yearly average. The dynamic version is better from April to November but a bit worse from January to March. It keeps less stock in the quiet months, and it needs a few weeks to notice when sales start climbing.

## Does a better forecast help?

I then tried Holt-Winters, a statistical model that follows the recent sales level and learns the weekly pattern. It cut the forecast error from 7.73 to 6.88 and was better on all 500 pairs. In the stock simulation it made almost no difference:

| Reorder point | Stockout days per year | Average stock (units) |
|---|---|---|
| Last 28 days, covers 3 days | 26.1 | 234.0 |
| Holt-Winters, covers 3 days | 25.6 | 233.1 |
| Last 28 days, covers 4 days | 1.0 | 294.0 |
| Holt-Winters, covers 4 days | 0.6 | 293.4 |

Even a perfect forecast of the next 3 days, with the same safety stock as Holt-Winters, still gave 24.7 stockout days, so the forecast was no longer the problem. The simulation checks the stock once a day, and by the time it orders, the stock is often already well below the reorder point. The reorder point has to cover the 3-day delivery plus the day until the next check.

Covering 4 days removes almost all stockouts but needs about 25% more stock. A lower safety level gives options in between (last 28 days, covers 4 days):

| Safety level | Stockout days per year | Average stock (units) |
|---|---|---|
| 50% | 9.5 | 259.9 |
| 60% | 7.2 | 265.1 |
| 70% | 5.0 | 270.9 |
| 80% | 3.3 | 277.2 |
| 90% | 1.8 | 286.5 |
| 95% | 1.0 | 294.0 |

Each avoided stockout day costs more than the one before: about 2 extra units between 50% and 60%, and about 9 between 90% and 95%. Which level is best depends on what a stockout costs compared with holding the extra stock.

## Limits

- I assumed a 3-day delivery and orders of one week of average sales. Neither comes from real data.
- I had no cost data, so I compare stockout days and stock levels but can't say what it would save in money.
- The dataset is very clean, with no missing days. I'd expect messier results in a real store.

## Next steps

- Add a holding cost and a lost-sales cost to find the cheapest safety level, and test several prices because the data has none.
- Build a small app where you pick a store and an item, change the delivery time, and see the reorder point.

## Run it

1. Get `train.csv` from the Kaggle competition "Store Item Demand Forecasting Challenge" and put it in a folder called `data`.
2. Create the environment:

   ```
   conda create -n demand python=3.12 pandas numpy matplotlib statsmodels jupyter ipykernel
   conda activate demand
   ```

3. Open `01_explore.ipynb` and run all cells. `python make_charts.py` redraws the monthly sales and stockout charts. `python compare_policies.py` repeats the Holt-Winters comparison; the first run takes about 35 minutes.