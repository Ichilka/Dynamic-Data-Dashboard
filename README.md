# Dynamic Data Dashboard

Open a CSV and get a chart that suits it. The dashboard works out what each column holds (dates, categories, numbers, IDs) and picks a sensible first view. You can change it from there.

![2,360 lottery draws, charted by how often each number came up](docs/lottery.png)

## What it does

- Reads each column's type, and shows you what it decided
- Compares categories with bars, and shows dates as a line
- Counts values inside lists, such as `20 36 37 48 67`
- Ignores ID columns, which are numbers but mean nothing on a chart
- Says the main point in a sentence above the chart

![Stock levels by product from the inventory sample](docs/inventory.png)

## Run it

You need [Python 3.10 or newer](https://www.python.org/downloads/).

```bash
git clone https://github.com/Ichilka/Dynamic-Data-Dashboard.git
cd Dynamic-Data-Dashboard
pip install -r requirements.txt
python dynamic_dashboard.py
```

Then open <http://127.0.0.1:8050>. Two sample files are built in, or choose **Open a CSV** for your own (up to 20 MB).

## How it is put together

| File | Job |
|---|---|
| `analysis.py` | Works out column types, summarises the data and draws the chart |
| `dynamic_dashboard.py` | The page and its controls |
| `winning_lottery_numbers.csv` | Lottery draws from [data.gov](https://data.gov) |
| `inventory_data.csv` | Made-up shop inventory |

Your file is read on your own computer and is not saved.

## Tests

```bash
pip install pytest
python -m pytest
```

Built with Dash, pandas and Plotly.
