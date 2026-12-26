# Report spec: stock plan

## 1. Identity

| | |
|---|---|
| **Readers** | Head of operations, buyers and the head of sales, on a laptop, every Monday. Recruiters, for two minutes. |
| **Decision** | How much stock to order, by which rule, and which customers to call |
| **After reading** | Change the ordering rule, place the order of Monday 12 December 2011, start the calls |
| **File** | `powerbi/StockPlan.pbip`, six pages of 1280 × 720 |

## 2. Model binding

The report uses the semantic model in `powerbi/StockPlan.SemanticModel` by relative path. The model reads Parquet tables written by dbt from `powerbi/data`. The parameter `DataFolder` switches between the repository on the web and a local folder.

## 3. Decisions

- One question per page, written above the headline.
- Headlines are conclusions with numbers. They are measures, so they change with every filter.
- Ideas that failed stay on the first page. They answer the question that everybody asks: "and what about our best customers?"
- Margin, holding cost and lead time are assumptions, so they are controls.
- The unfinished month of December 2011 is left out of the table of returning customers.

## 4. Narrative

| Page | Question | Answer |
|---|---|---|
| Decision | How much stock should we hold? | Two changes to the rule pay, stock by customer value does not |
| Simulator | What if our costs are different? | The new rule stays cheaper in all 25 combinations |
| Order list | What do we order on Monday? | The level for each product, largest difference first |
| Customers | Which customers should we call? | 72 key customers who are late by their own rhythm |
| Data quality | Can the data be trusted? | What comes off the file, and which tests guard it |
| Product (drill-through) | How does one product sell, and how much do we hold? | Weekly demand, buyers and countries |

## 5. Tone and signature

**Tone:** a trade paper. White masthead with tabs, ink on light grey, one blue for "the new rule".
**Signature:** the league table of ideas. All ideas in pounds a year on one axis, the good and the bad ones.

## 6. Design system

| Role | Colour |
|---|---|
| Ink | `#1F2430` |
| Accent: the new rule, savings | `#0F6E9A` |
| Needs attention: silence, losses, missing reasons | `#E4570B` |
| Comparison: the simple rule, other customers | `#D3D6DC`, `#A9AEB8` |
| Page, card | `#F3F5F7`, `#FFFFFF` |

Segoe UI. Headline 18.5 pt, card title 12 pt, body 9 to 10 pt, key figure 22 pt. Bars start at zero, no second axis, no gauge. Colour never stands alone: signs, labels or position say the same.

## 7. Model requirements

- 27 tables, 23 relationships, 141 measures in display folders, every measure with a description.
- What-if tables for margin and holding cost, a table of lead times.
- `Policy Replay` with the result of every rule, lead time and safety factor, so that DAX finds the best factor for any assumption.
- Text measures for headlines, notes and card titles, and one measure that draws a small SVG in each row.

## 8. Implementation notes

- The Power BI files are written by a script and checked with `powerbi-report-author validate`: 0 errors, 0 warnings.
- Every number on the pages was computed again from the Parquet tables with SQL, without DAX, for the default view and for several filters.
- Filter pane hidden. Filters are on the page, where the reader can see them.
- The layout below is read back from the finished report.

## 9. Canonical design contract

```yaml
Design Brief:
  generated_by: powerbi-report-cli
  contract_version: 1
  mode: greenfield
  design_identity:
    tone: "Trade paper: white masthead with tabs, ink on light grey, one blue accent"
    signature: "A league table of all ideas in pounds a year, failed ones included"
  archetype: Executive
  navigation_model: page_navigator
  color_map:
    - measure: "_Measures[Saving]"
      color: "#0F6E9A"
      tint: "#BFDCE8"
    - measure: "_Measures[Cost, Simple Rule]"
      color: "#A9AEB8"
      tint: "#D3D6DC"
    - measure: "_Measures[Sales at Risk]"
      color: "#E4570B"
      tint: "#F9D5C2"
    - measure: "_Measures[Written Off without a Reason]"
      color: "#E4570B"
      tint: "#F9D5C2"
  pages:
    - name: "Decision"
      role: landing
      archetype: Executive
      layout_variant: A
      variant_rationale: "One recommendation carried by a ranking of ideas: the ranking is the hero, the steps stand beside it."
      navigation:
        - { element: page_navigator, action: PageNavigation }
      page_background: "#F3F5F7"
      layout_contract:
        canvas: { width: 1280, height: 720, margin: 24, gutter: 16, snap: 2 }
        grid:
          columns: 12
          rows: 12
          regions:
            pageNavigator_1: [7, 1, 13, 2]
            cardVisual_1: [1, 3, 13, 5]
            clusteredBarChart_1: [1, 5, 7, 13]
            lineChart_1: [7, 5, 13, 9]
        placements:
          - { id: pageNavigator_1, region: pageNavigator_1, kind: pageNavigator, field_bindings: [] }
          - { id: cardVisual_1, region: cardVisual_1, kind: cardVisual, field_bindings: ["Cost, New Rule", "Saving", "Stock, New Rule", "Lost Sales, New Rule"] }
          - { id: clusteredBarChart_1, region: clusteredBarChart_1, kind: clusteredBarChart, field_bindings: ["Lever.Idea with Saving", "Idea Saving"] }
          - { id: lineChart_1, region: lineChart_1, kind: lineChart, field_bindings: ["Date.Week", "Stock in the Week, Simple Rule", "Stock in the Week, New Rule"] }
        space_audit:
          content_cell_count: 120
          placed_cell_count: 96
          empty_cell_pct: 20
          unplaced_regions: []
          balance_rationale: "Cards fill the page edge to edge. Cells without a visual hold headlines and card titles."
    - name: "Simulator"
      role: detail
      archetype: Analytical
      layout_variant: B
      variant_rationale: "Three assumptions change every visual, so they sit on top in one row and the answers follow below."
      navigation:
        - { element: page_navigator, action: PageNavigation }
      page_background: "#F3F5F7"
      layout_contract:
        canvas: { width: 1280, height: 720, margin: 24, gutter: 16, snap: 2 }
        grid:
          columns: 12
          rows: 12
          regions:
            pageNavigator_1: [7, 1, 13, 2]
            slicer_1: [1, 3, 4, 5]
            slicer_2: [4, 3, 7, 5]
            advancedSlicerVisual_1: [7, 4, 13, 5]
            cardVisual_1: [1, 5, 13, 7]
            lineChart_1: [1, 7, 6, 13]
            columnChart_1: [6, 7, 9, 13]
            pivotTable_1: [9, 7, 13, 13]
        placements:
          - { id: pageNavigator_1, region: pageNavigator_1, kind: pageNavigator, field_bindings: [] }
          - { id: slicer_1, region: slicer_1, kind: slicer, field_bindings: ["Gross Margin.Value"] }
          - { id: slicer_2, region: slicer_2, kind: slicer, field_bindings: ["Holding Cost.Value"] }
          - { id: advancedSlicerVisual_1, region: advancedSlicerVisual_1, kind: advancedSlicerVisual, field_bindings: ["Lead Time.Lead Time"] }
          - { id: cardVisual_1, region: cardVisual_1, kind: cardVisual, field_bindings: ["Saving", "Cash Freed", "Lost Sales, New Rule", "Best Cover, New Rule"] }
          - { id: lineChart_1, region: lineChart_1, kind: lineChart, field_bindings: ["Cover.Cover", "Cost Curve, Simple Rule", "Cost Curve, New Rule", "Lowest Point, Simple Rule", "Lowest Point, New Rule"] }
          - { id: columnChart_1, region: columnChart_1, kind: columnChart, field_bindings: ["Rule.Rule", "Keeping Stock", "Lost Margin"] }
          - { id: pivotTable_1, region: pivotTable_1, kind: pivotTable, field_bindings: ["Holding Step.Holding", "Margin Step.Margin", "Saving"] }
        space_audit:
          content_cell_count: 120
          placed_cell_count: 114
          empty_cell_pct: 5
          unplaced_regions: []
          balance_rationale: "Cards fill the page edge to edge. Cells without a visual hold headlines and card titles."
    - name: "Order list"
      role: detail
      archetype: Operational
      layout_variant: A
      variant_rationale: "A buyer works through a list, so the table takes the largest area."
      navigation:
        - { element: page_navigator, action: PageNavigation }
      page_background: "#F3F5F7"
      layout_contract:
        canvas: { width: 1280, height: 720, margin: 24, gutter: 16, snap: 2 }
        grid:
          columns: 12
          rows: 12
          regions:
            pageNavigator_1: [7, 1, 13, 2]
            cardVisual_1: [1, 3, 10, 5]
            advancedSlicerVisual_1: [10, 4, 13, 5]
            tableEx_1: [1, 5, 9, 13]
            lineChart_1: [8, 5, 13, 9]
            clusteredBarChart_1: [8, 9, 13, 13]
        placements:
          - { id: pageNavigator_1, region: pageNavigator_1, kind: pageNavigator, field_bindings: [] }
          - { id: cardVisual_1, region: cardVisual_1, kind: cardVisual, field_bindings: ["Products to Order", "Target Value", "Target Value, Simple Rule", "Stock Avoided"] }
          - { id: advancedSlicerVisual_1, region: advancedSlicerVisual_1, kind: advancedSlicerVisual, field_bindings: ["Product.ABC Class"] }
          - { id: tableEx_1, region: tableEx_1, kind: tableEx, field_bindings: ["Product.Product", "Product.ABC Class", "Usual Weekly Units", "Order-up-to Level", "Order-up-to Level, Simple Rule", "Bulk Limit"] }
          - { id: lineChart_1, region: lineChart_1, kind: lineChart, field_bindings: ["Product Week.week_start_date", "Weekly Units, Regular"] }
          - { id: clusteredBarChart_1, region: clusteredBarChart_1, kind: clusteredBarChart, field_bindings: ["Product.ABC Class", "Target Value", "Target Value, Simple Rule"] }
        space_audit:
          content_cell_count: 120
          placed_cell_count: 117
          empty_cell_pct: 2
          unplaced_regions: []
          balance_rationale: "Cards fill the page edge to edge. Cells without a visual hold headlines and card titles."
    - name: "Customers"
      role: detail
      archetype: Operational
      layout_variant: B
      variant_rationale: "A list to work through, with the proof that it works beside it."
      navigation:
        - { element: page_navigator, action: PageNavigation }
      page_background: "#F3F5F7"
      layout_contract:
        canvas: { width: 1280, height: 720, margin: 24, gutter: 16, snap: 2 }
        grid:
          columns: 12
          rows: 12
          regions:
            pageNavigator_1: [7, 1, 13, 2]
            cardVisual_1: [1, 3, 13, 5]
            tableEx_1: [1, 5, 8, 13]
            clusteredColumnChart_1: [8, 5, 13, 8]
            pivotTable_1: [8, 8, 13, 13]
        placements:
          - { id: pageNavigator_1, region: pageNavigator_1, kind: pageNavigator, field_bindings: [] }
          - { id: cardVisual_1, region: cardVisual_1, kind: cardVisual, field_bindings: ["Customers to Call", "Sales of Listed Customers", "Sales at Risk", "Gone, on the List"] }
          - { id: tableEx_1, region: tableEx_1, kind: tableEx, field_bindings: ["Customer.Customer", "Customer.Home Country", "Sales of Listed Customers", "Usual Gap", "Silent Days", "Silence Picture"] }
          - { id: clusteredColumnChart_1, region: clusteredColumnChart_1, kind: clusteredColumnChart, field_bindings: ["Call Backtest.List Month", "Gone, on the List", "Gone, Other Key Customers"] }
          - { id: pivotTable_1, region: pivotTable_1, kind: pivotTable, field_bindings: ["Customer Month.First Order Quarter", "Customer Month.Months since First Order", "Ordered Again"] }
        space_audit:
          content_cell_count: 120
          placed_cell_count: 120
          empty_cell_pct: 0
          unplaced_regions: []
          balance_rationale: "Cards fill the page edge to edge. Cells without a visual hold headlines and card titles."
    - name: "Data quality"
      role: detail
      archetype: Operational
      layout_variant: C
      variant_rationale: "Three short charts show size, cause and guard. The issue list below has the detail."
      navigation:
        - { element: page_navigator, action: PageNavigation }
      page_background: "#F3F5F7"
      layout_contract:
        canvas: { width: 1280, height: 720, margin: 24, gutter: 16, snap: 2 }
        grid:
          columns: 12
          rows: 12
          regions:
            pageNavigator_1: [7, 1, 13, 2]
            clusteredBarChart_1: [1, 3, 6, 8]
            clusteredBarChart_2: [6, 3, 10, 8]
            clusteredBarChart_3: [10, 3, 13, 8]
            tableEx_1: [1, 7, 13, 13]
        placements:
          - { id: pageNavigator_1, region: pageNavigator_1, kind: pageNavigator, field_bindings: [] }
          - { id: clusteredBarChart_1, region: clusteredBarChart_1, kind: clusteredBarChart, field_bindings: ["Sales Step.Step", "Taken Off"] }
          - { id: clusteredBarChart_2, region: clusteredBarChart_2, kind: clusteredBarChart, field_bindings: ["Stock Adjustment.Reason", "Written Off"] }
          - { id: clusteredBarChart_3, region: clusteredBarChart_3, kind: clusteredBarChart, field_bindings: ["dbt Test.Kind", "Tests Passed"] }
          - { id: tableEx_1, region: tableEx_1, kind: tableEx, field_bindings: ["Data Issue.Issue", "Affected", "Data Issue.Unit", "Data Issue.Treatment", "Data Issue.Guarded By"] }
        space_audit:
          content_cell_count: 120
          placed_cell_count: 120
          empty_cell_pct: 0
          unplaced_regions: []
          balance_rationale: "Cards fill the page edge to edge. Cells without a visual hold headlines and card titles."
    - name: "Product"
      role: drillthrough
      archetype: Analytical
      layout_variant: A
      variant_rationale: "One product over time: the demand history takes the full width."
      navigation:
        - { element: button, action: Back }
        - { element: page_navigator, action: PageNavigation }
      page_background: "#F3F5F7"
      layout_contract:
        canvas: { width: 1280, height: 720, margin: 24, gutter: 16, snap: 2 }
        grid:
          columns: 12
          rows: 12
          regions:
            pageNavigator_1: [7, 1, 13, 2]
            actionButton_1: [11, 2, 13, 3]
            cardVisual_1: [1, 3, 13, 5]
            columnChart_1: [1, 5, 13, 9]
            tableEx_1: [1, 9, 7, 13]
            clusteredBarChart_1: [7, 9, 13, 13]
        placements:
          - { id: pageNavigator_1, region: pageNavigator_1, kind: pageNavigator, field_bindings: [] }
          - { id: actionButton_1, region: actionButton_1, kind: actionButton, field_bindings: [] }
          - { id: cardVisual_1, region: cardVisual_1, kind: cardVisual, field_bindings: ["Sales, Last 52 Weeks", "Customers, Last 52 Weeks", "Stock of the Product, New Rule", "Bulk Share of Sales"] }
          - { id: columnChart_1, region: columnChart_1, kind: columnChart, field_bindings: ["Date.Week", "Weekly Units, Regular", "Weekly Units, Bulk"] }
          - { id: tableEx_1, region: tableEx_1, kind: tableEx, field_bindings: ["Customer.Customer", "Customer.Home Country", "Customer.Value Tier", "Units Sold", "Gross Sales"] }
          - { id: clusteredBarChart_1, region: clusteredBarChart_1, kind: clusteredBarChart, field_bindings: ["Country.Country", "Gross Sales"] }
        space_audit:
          content_cell_count: 120
          placed_cell_count: 120
          empty_cell_pct: 0
          unplaced_regions: []
          balance_rationale: "Cards fill the page edge to edge. Cells without a visual hold headlines and card titles."
  interaction_pattern:
    drill_targets: [Product]
    cross_filter_rules: Filter
  accessibility:
    alt_text_strategy: "headline and structure"
    contrast_notes: "Body text at least 4.5:1 on cards. Series colours checked for colour-blind readers, and labelled."
  theme:
    base: custom theme in StaticResources
    user_overrides: none
```
