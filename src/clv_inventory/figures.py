"""Charts for the README and the executive report. Every number and title is read from the results.

Run:  python -m clv_inventory.figures
"""

from __future__ import annotations

import json

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from .config import DATABASE, FIGURES, METRICS  # noqa: E402

INK, SOFT, MUTED, LINE = "#1F2430", "#5C6370", "#A9AEB8", "#E4E6EA"
BLUE, ORANGE = "#0F6E9A", "#E4570B"  # checked for colour-blind readers and for contrast on white

plt.rcParams.update(
    {
        "font.family": ["Segoe UI", "DejaVu Sans"],
        "font.size": 11,
        "text.color": INK,
        "axes.labelcolor": SOFT,
        "axes.edgecolor": LINE,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.color": SOFT,
        "ytick.color": SOFT,
        "figure.dpi": 100,
        "savefig.dpi": 200,
    }
)


def query(sql: str) -> pd.DataFrame:
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        return connection.execute(sql).df()


def canvas(title: str, subtitle: str, height: float = 4.4, left: float = 0.09):
    """A figure whose title states the finding and whose subtitle says what is plotted."""
    figure, axis = plt.subplots(figsize=(9.6, height))
    figure.subplots_adjust(left=left, right=0.96, top=1 - 1.0 / height, bottom=0.62 / height)
    figure.text(0.02, 1 - 0.18 / height, title, fontsize=15, fontweight="bold", va="top")
    figure.text(0.02, 1 - 0.52 / height, subtitle, fontsize=11, color=SOFT, va="top")
    axis.tick_params(length=0)
    return figure, axis


def save(figure, name: str) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    figure.savefig(FIGURES / f"{name}.png", facecolor="white")
    plt.close(figure)


def signed(value: float) -> str:
    return f"{value:+.0f}".replace("-", "−")


def levers() -> None:
    table = query("select * from marts.mart_lever_saving where lever_group <> 'Total' order by lever_sort")
    figure, axis = canvas(
        "The money is in bulk orders, season and lead time, not in customer value",
        "Saving per year in thousand pounds against the rule without the idea. Lines: 95% interval",
        height=5.6,
        left=0.29,
    )
    refines = table["lever_group"] != "Change the rule"
    positions = table["lever_sort"] + 1.3 * refines
    for position, row in zip(positions, table.itertuples(), strict=True):
        amount = row.saving_gbp / 1e3
        color = BLUE if row.lever_group == "Change the rule" else ORANGE if amount < -10 else MUTED
        axis.barh(position, amount, height=0.55, color=color)
        edge = amount
        if pd.notna(row.saving_low_gbp):
            low, high = row.saving_low_gbp / 1e3, row.saving_high_gbp / 1e3
            axis.plot([low, high], [position, position], color=INK, lw=1.2)
            edge = high if amount >= 0 else low
        side, align = (4, "left") if amount >= 0 else (-4, "right")
        axis.text(edge + side, position, signed(amount), va="center", ha=align, fontweight="bold")
    axis.axvline(0, color=SOFT, lw=1.2)
    axis.set_yticks(positions, table["lever_name"])
    axis.tick_params(axis="y", labelcolor=INK)
    axis.set_ylim(max(positions) + 0.6, -0.1)
    axis.set_xlim(-245, 130)
    axis.set_xticks([])
    axis.spines[["left", "bottom"]].set_visible(False)
    column = axis.get_yaxis_transform()
    for name, rows in table.groupby("lever_group"):
        top = positions[rows.index].min() - 0.75
        axis.text(-0.018, top, name, transform=column, ha="right", va="center", color=BLUE, fontweight="bold")
    save(figure, "levers")


def stock_path() -> None:
    table = query("select * from marts.fct_policy_week order by week_start_date")
    wide = table.pivot(index="week_start_date", columns="rule_key", values="stock_gbp") / 1e6
    gap = wide["simple"] - wide["recommended"]
    figure, axis = canvas(
        "After Christmas the simple rule keeps buying for Christmas",
        "Stock at selling price, million pounds, the same products and orders replayed under both rules",
    )
    axis.fill_between(
        wide.index, wide["recommended"], wide["simple"], where=gap > 0, color=ORANGE, alpha=0.10, lw=0
    )
    for key, color, name, shift in (
        ("simple", MUTED, "Simple rule", 0.09),
        ("recommended", BLUE, "New rule", -0.26),
    ):
        axis.plot(wide.index, wide[key], color=color, lw=2.4, solid_capstyle="round")
        axis.text(wide.index[21], wide[key].iloc[21] + shift, name, color=INK, fontweight="bold")
    peak = gap.idxmax()
    axis.plot([peak, peak], wide.loc[peak, ["recommended", "simple"]], color=ORANGE, lw=1.5)
    axis.text(
        peak + pd.Timedelta(days=5),
        wide.loc[peak].mean(),
        f"£{gap.max():.1f}M more\non the shelf\nin mid-January",
        va="center",
    )
    axis.set_ylim(0, wide.max().max() * 1.15)
    axis.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    axis.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    axis.grid(axis="y", color=LINE, lw=1)
    axis.set_axisbelow(True)
    axis.spines[["left", "bottom"]].set_visible(False)
    save(figure, "stock_path")


def cost_curve(metrics: dict) -> None:
    a = metrics["assumptions"]
    table = query(
        f"""
        select
            rule_key,
            cover,
            sum(
                average_stock_gbp * n_weeks / 51 * {1 - a["gross_margin"]} * {a["holding_cost"]}
                + lost_sales_gbp * {a["gross_margin"]} * 52 / 51
            ) / 1e3 as cost
        from marts.fct_policy_replay
        where lead_time_weeks = {a["lead_time_weeks"]}
            and rule_key <> 'bulk_quoted'
            and cover between 1.2 and 4.3
        group by all
        order by all
        """
    )
    wide = table.pivot(index="cover", columns="rule_key", values="cost")
    saving = metrics["stock"]["saving_share"]
    figure, axis = canvas(
        f"The new rule is cheaper at every stock level, by {saving:.0%} at its best",
        "Cost per year in thousand pounds: holding stock plus margin on lost sales, by size of the target",
    )
    for key, color, name in (("simple", MUTED, "Simple rule"), ("recommended", BLUE, "New rule")):
        line = wide[key]
        best = line.idxmin()
        axis.plot(line.index, line, color=color, lw=2.4, solid_capstyle="round")
        axis.scatter(best, line[best], s=90, color=color, edgecolor="white", lw=2, zorder=3)
        axis.text(best, line[best] - 30, f"£{line[best]:.0f}K", ha="center", va="top", fontweight="bold")
        axis.text(line.index[-1] + 0.05, line.iloc[-1], name, va="center", fontweight="bold")
    axis.set_ylim(0, wide.max().max() * 1.08)
    axis.set_xlim(1.1, 5.1)
    axis.set_xlabel("Target stock as a multiple of the demand expected until the next delivery")
    axis.grid(axis="y", color=LINE, lw=1)
    axis.set_axisbelow(True)
    axis.spines[["left", "bottom"]].set_visible(False)
    save(figure, "cost_curve")


def seasonal_clock() -> None:
    table = query("select * from marts.mart_call_backtest order by cutoff_date")
    without, steady = table["orders_ratio_standard_model"] - 1, table["orders_ratio_seasonal_model"] - 1
    figure, axis = canvas(
        f"Without season the customer model is off by {signed(100 * without.min())}% to "
        f"{signed(100 * without.max())}%, with it by a steady {signed(100 * steady.mean())}%",
        "Orders predicted for the next 26 weeks divided by real orders, at seven past dates. 1 is perfect",
    )
    x = range(len(table))
    axis.axhline(1, color=SOFT, lw=1.5, ls=(0, (6, 4)))
    axis.text(0, 0.96, "Real orders", color=SOFT, va="top")
    for column, color, name, side in (
        ("orders_ratio_standard_model", MUTED, "Standard BG/NBD", 0.06),
        ("orders_ratio_seasonal_model", BLUE, "With a seasonal clock", -0.1),
    ):
        axis.plot(x, table[column], color=color, lw=2.4, marker="o", ms=9, mec="white", mew=2)
        axis.text(0, table[column].iloc[0] + side, name, fontweight="bold", va="center")
    axis.set_xticks(x, [f"{d:%d %b %Y}" for d in table["cutoff_date"]])
    axis.set_xlim(-0.4, len(table) - 0.1)
    axis.set_ylim(0.8, 1.9)
    axis.grid(axis="y", color=LINE, lw=1)
    axis.set_axisbelow(True)
    axis.spines[["left", "bottom"]].set_visible(False)
    save(figure, "seasonal_clock")


def call_list(metrics: dict) -> None:
    table = query("select * from marts.mart_call_backtest order by cutoff_date")
    found = metrics["customers"]["backtest"]
    figure, axis = canvas(
        f"{found['gone_share_listed']:.0%} of the customers on the list did not come back, "
        f"against {found['gone_share_others']:.0%} of the others",
        "Share of key customers without an order in the 26 weeks after each date",
    )
    for x, row in enumerate(table.itertuples()):
        axis.plot([x, x], [row.others_gone_share, row.listed_gone_share], color=LINE, lw=6, zorder=1)
        axis.scatter(x, row.others_gone_share, s=110, color=MUTED, edgecolor="white", lw=2, zorder=2)
        axis.scatter(x, row.listed_gone_share, s=110, color=BLUE, edgecolor="white", lw=2, zorder=2)
        axis.text(
            x, row.listed_gone_share + 0.035, f"{row.listed_gone_share:.0%}", ha="center", fontweight="bold"
        )
        axis.text(x, row.others_gone_share - 0.06, f"{row.others_gone_share:.0%}", ha="center", color=SOFT)
    axis.scatter([], [], s=80, color=BLUE, label="On the call list")
    axis.scatter([], [], s=80, color=MUTED, label="Other key customers")
    axis.legend(loc="upper center", bbox_to_anchor=(0.45, -0.07), ncols=2, frameon=False, labelcolor=SOFT)
    axis.set_xticks(range(len(table)), [f"{d:%d %b %Y}" for d in table["cutoff_date"]])
    axis.set_yticks([])
    axis.set_ylim(-0.04, 0.62)
    axis.spines[["left", "bottom"]].set_visible(False)
    save(figure, "call_list")


def sales_bridge() -> None:
    steps = query("select * from marts.mart_sales_reconciliation order by step_sort")
    first, last = steps["amount_gbp"].iloc[0], steps["amount_gbp"].iloc[-1]
    figure, axis = canvas(
        f"A quick filter overstates product sales by {first / last - 1:.0%}",
        "Million pounds, from all lines with a positive amount to net product sales",
        height=4.2,
        left=0.28,
    )
    running = 0.0
    for position, row in enumerate(steps.itertuples()):
        total = position in (0, len(steps) - 1)
        start = 0 if total else running + row.amount_gbp
        color = MUTED if position == 0 else BLUE if total else ORANGE
        axis.barh(position, abs(row.amount_gbp), left=start, height=0.5, color=color)
        label = f"{row.amount_gbp / 1e6:.1f}" if total else f"−{abs(row.amount_gbp) / 1e6:.2f}"
        axis.text(start + abs(row.amount_gbp) + first * 0.01, position, label, va="center", fontweight="bold")
        running = row.amount_gbp if position == 0 else running + (0 if total else row.amount_gbp)
    axis.set_yticks(range(len(steps)), steps["step_name"])
    axis.tick_params(axis="y", labelcolor=INK)
    axis.invert_yaxis()
    axis.set_xlim(0, first * 1.08)
    axis.set_xticks([])
    axis.spines[["bottom"]].set_visible(False)
    save(figure, "sales_bridge")


def main() -> None:
    metrics = json.loads(METRICS.read_text(encoding="utf-8"))
    levers()
    stock_path()
    cost_curve(metrics)
    seasonal_clock()
    call_list(metrics)
    sales_bridge()
    print(f"figures saved in {FIGURES}")


if __name__ == "__main__":
    main()
