# Draws the two charts in the README. Run it from the project folder:
#   python make_charts.py
import pandas as pd
import matplotlib.pyplot as plt

BLUE, ORANGE, INK, GREY = "#257de0", "#f47230", "#191919", "#666666"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def clean(ax, title):
    ax.set_title(title, loc="left", color=INK, fontsize=13)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#c2c2c2")
    ax.grid(axis="y", color="#e7e7e7")
    ax.set_axisbelow(True)
    ax.tick_params(colors=GREY, length=0)


df = pd.read_csv("data/train.csv", parse_dates=["date"])
sales = df.pivot(index="date", columns=["store", "item"], values="sales")

# Chart 1: total sales per month
monthly = sales.sum(axis=1).resample("MS").sum() / 1000
fig, ax = plt.subplots(figsize=(9, 3.8))
ax.plot(monthly.index, monthly, color=BLUE, linewidth=2)
ax.set_ylim(0)
ax.set_ylabel("Thousand units", color=GREY)
clean(ax, "Total sales per month, 10 stores and 50 items")
fig.savefig("images/monthly_sales.png", dpi=200, bbox_inches="tight")


# Chart 2: stockout days per month, same simulation as in the notebook
def stockout_months(demand, reorder_points, order_size):
    stock = order_size
    truck_day = None
    months = []
    for day in range(len(demand)):
        wanted = demand.iloc[day]
        if wanted > stock:
            months.append(demand.index[day].month)
        stock = max(stock - wanted, 0)
        if day == truck_day:
            stock = stock + order_size
            truck_day = None
        if stock <= reorder_points.iloc[day] and truck_day is None:
            truck_day = day + 3
    return months


ma4 = (sales.shift(7) + sales.shift(14) + sales.shift(21) + sales.shift(28)) / 4
safety3 = (sales - ma4).rolling(3).sum().loc["2016"].quantile(0.95)
avg_2016 = sales.loc["2016"].mean()
recent = sales.rolling(28).mean().loc["2017"]

static, dynamic = [], []
for pair in sales.columns:
    demand = sales[pair].loc["2017"]
    order_size = round(7 * avg_2016[pair])
    fixed = pd.Series(3 * avg_2016[pair] + safety3[pair], index=demand.index)
    static += stockout_months(demand, fixed, order_size)
    dynamic += stockout_months(demand, 3 * recent[pair] + safety3[pair], order_size)

pairs = len(sales.columns)
static = pd.Series(static).value_counts().reindex(range(1, 13), fill_value=0) / pairs
dynamic = pd.Series(dynamic).value_counts().reindex(range(1, 13), fill_value=0) / pairs
print("Stockout days per pair:", round(static.sum(), 1), "static,", round(dynamic.sum(), 1), "dynamic")

fig, ax = plt.subplots(figsize=(9, 3.8))
ax.bar([m - 0.19 for m in range(12)], static, width=0.34, color=ORANGE, label="Static reorder point")
ax.bar([m + 0.19 for m in range(12)], dynamic, width=0.34, color=BLUE, label="Dynamic reorder point")
ax.set_xticks(range(12), MONTHS)
ax.set_ylabel("Days per store-item pair", color=GREY)
clean(ax, "Average stockout days per month, 2017 simulation, 500 pairs")
ax.legend(frameon=False, labelcolor=INK, loc="upper right")
fig.savefig("images/stockouts_500_pairs.png", dpi=200, bbox_inches="tight")
print(pd.DataFrame({"static": static, "dynamic": dynamic}).round(2))