# Retail Sales ETL & Analysis

Cleans 9,994 retail orders with Python, loads them into SQL Server and answers five sales questions in SQL.

```mermaid
flowchart LR
    A[orders.csv] --> B[pandas: clean and derive] --> C[(SQL Server)] --> D[SQL analysis]
```

## What the Python step does

- Treats `Not Available` and `unknown` as missing values.
- Renames columns to lower case with underscores.
- Derives discount, sale price and profit for each order line.
- Parses order dates and drops the columns no longer needed.
- Loads the result into SQL Server with pandas and SQLAlchemy.

## What the data says

| Question | Answer |
|---|---|
| Did sales grow? | 1.10M in 2022 to 1.12M in 2023, up 2.3% |
| Which region sells most? | West (700K), then East (654K), Central (484K) and South (378K) |
| Which sub-category grew most? | Machines, up 35K from 2022 to 2023 |
| When did each category peak? | Furniture: Oct 2022. Office Supplies: Feb 2023. Technology: Oct 2023 |

`List Price` in this dataset is the total for the order line, not the price of one unit: for the same product it rises with quantity. Sales are therefore not multiplied by quantity.

`SQL_code.sql` also ranks the top 10 products and the top 5 products in each region, and compares 2022 with 2023 month by month.

**Built with:** Python, pandas, SQLAlchemy, SQL Server (T-SQL), Jupyter.
