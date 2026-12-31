# Stock plan: executive report

*For the head of operations, the head of sales and finance. Data: two years of orders up to 9 December 2011. Amounts are per year unless stated.*

## The decision

**Approve two changes to the ordering rule, starting with the order of Monday 12 December 2011.** If every bulk customer accepts a delivery date, they save £123,000 a year (95% interval £104,000 to £142,000), free £297,000 of cash, and lose fewer sales to empty shelves. If half of them accept, they save £55,000. The season rule alone saves £29,000, and no customer has to agree to it.

All numbers assume a 40% margin, a holding cost of 25% a year and 4 weeks from order to delivery. None of the three is in the data.

| | Simple rule | New rule |
|---|---:|---:|
| Cost of stock and empty shelves | £442,000 | £319,000 |
| Cash tied up in stock, at purchase price | £1,016,000 | £719,000 |
| Sales lost to empty shelves | 7.5% | 5.9% |

The simple rule orders up to 2.5 times the sales expected from the last 12 weeks. We do not know the rule the company uses today, so this is the yardstick. The new rule is shown with every bulk customer accepting. A bulk order that is refused would come on top of the 5.9%.

![Saving of every idea](../figures/levers.png)

## What the saving depends on

| Bulk sales that accept a delivery date | Saving a year | 95% interval |
|---|---:|---:|
| 100% | £123,000 | £104,000 to £142,000 |
| 80% | £96,000 | £79,000 to £112,000 |
| 60% | £69,000 | £54,000 to £83,000 |
| 50% | £55,000 | £40,000 to £69,000 |
| 40% | £42,000 | £27,000 to £56,000 |
| Season rule only, nobody has to wait | £29,000 | £20,000 to £39,000 |

An order that is refused counts as lost, with its whole margin. Taken on its own, the bulk rule stops paying at about 37% acceptance.

**Ten customers place 65% of all bulk sales.** Ten phone calls show where in this table we are, before anything changes in the order system.

## Key findings

**1. Very large orders inflate the stock.** Orders above 8 weeks of normal sales are 4.5% of sales, but the rule reads them as a trend. In May 2011 one customer bought 888 cat bowls, 92 normal weeks of sales, and did not buy that bowl again. A week later the rule raises the stock level from 84 bowls to 1,010, ready for a second order that never comes. Giving these orders a delivery date saves up to £85,800.

**2. In January the shelves are full of Christmas.** The units sold in a week fell by 64% after last Christmas. A rule that looks back 12 weeks does not see it coming, and in mid-January it holds £1.4M more stock at selling price. Following last year's season saves another £37,200.

**3. Special stock for special customers does not pay.** Holding back the last units for key customers protects £45,000 of their sales and turns away £111,000 of other sales. It would only pay if a pound from a key customer were worth 2.5 pounds from anyone else. ABC classes, the textbook method, add about £6,300, and that could be chance.

**4. Key customers matter in sales, not in the warehouse.** 851 customers bring 73% of all sales with a customer number. 72 of them have gone silent for longer than their own rhythm explains, and £121,000 of yearly sales is at risk after credit notes. The Power BI page shows £134,000, which is before credit notes. When we made the same list on 7 past dates, 46% of the customers on it did not come back within half a year, against 11% of the other key customers.

**5. £486,000 of stock disappears without a reason.** That is the value at selling price of write-offs with an empty note. Damage, the largest known reason, is £326,000.

![Stock under both rules](../figures/stock_path.png)

## Three recommendations

| | What | Who decides | Worth | What it needs |
|---|---|---|---|---|
| **1** | Orders above 8 weeks of normal sales get a delivery date | Head of sales | up to £85,800 | First a call to the ten largest bulk buyers. Then a limit per product in the order screen (it is in the order list). It pays if at least 37% of the bulk sales accept the wait. |
| **2** | Every order follows last year's season | Head of operations | £37,200 on top of the first, £29,000 alone | The weekly order list from this project. First use: 12 December, 2,147 products, £0.86M instead of £2.88M. |
| **3** | Ask suppliers for delivery in 2 weeks | Purchasing | up to £70,300 | Offers from the suppliers of class A products. Each week less is worth about £35,000, which is the most it may cost. |

**Start this week as well:** call the 72 customers, but only half of them, chosen at random. Comparing both halves shows what a call brings. About 322 names are needed for a clear answer, which takes 11 months at the current rate, so the list has to be run every month.

## Risks and how we handle them

| Risk | What we know | What we do |
|---|---|---|
| The assumptions are wrong | For margins of 30% to 50% and holding costs of 15% to 35% the saving is £89,000 to £148,000, with every bulk customer accepting. The new rule is cheaper in all 25 cases. | Finance confirms margin and holding cost. The simulator shows the new answer at once. |
| Bulk customers leave when they have to wait | Bulk sales of the steered products are £338,000 a year at average selling prices, £281,000 as invoiced. Recommendation 1 breaks even at 37% acceptance. The ten largest bulk buyers are all among the 19 largest customers. | Ask before the rule goes live. Track the acceptance from week one. Keep stock for the buyers who refuse and order regularly. |
| This year's season is different | The season comes from one Christmas. | Check the forecast in the first weeks of January and lower its weight if it misses. |
| Demand was higher than sales | Lost orders are not in the file, so lost sales are a lower bound. | Record requests for products that are out of stock. |

## What we do not recommend

- Stock levels by customer value or by ABC class. They were tested on the same orders and did not beat one rule for all.
- Tuning the stock level of every product on its own history. It looks best on the half-year it learned from. Judged on the other half-year it costs £175,000 a year more, because it learns noise.
