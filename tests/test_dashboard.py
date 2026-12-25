import base64
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
import dynamic_dashboard as dashboard
from analysis import SPREAD, column_kind, default_view, describe, draw, read_upload, summarise


def upload(text, encoding="utf-8"):
    return "data:text/csv;base64," + base64.b64encode(text.encode(encoding)).decode()


def test_inventory_columns():
    table = pd.read_csv(ROOT / "inventory_data.csv")
    kinds = describe(table)
    assert kinds["Product ID"] == "id"
    assert kinds["Category"] == "category"
    assert kinds["Restock Date"] == "date"
    assert kinds["Price"] == "number"


def test_lottery_counts_every_ball():
    table = pd.read_csv(ROOT / "winning_lottery_numbers.csv")
    kinds = describe(table)
    assert (kinds["Draw Date"], kinds["Winning Numbers"]) == ("date", "list")
    assert default_view(kinds) == ("Winning Numbers", SPREAD)
    data, chart, _ = summarise(table, kinds, "Winning Numbers", SPREAD)
    assert chart == "spread"
    assert data["value"].sum() == table["Winning Numbers"].str.split().str.len().sum()


def test_average_and_total():
    table = pd.DataFrame({"kind": ["a", "a", "b"], "price": [1.0, 3.0, 10.0]})
    kinds = describe(table)
    average = summarise(table, kinds, "price", "kind", "mean")[0].set_index("label")["value"]
    total = summarise(table, kinds, "price", "kind", "sum")[0].set_index("label")["value"]
    assert (average["a"], total["a"], total["b"]) == (2, 4, 10)


def test_every_view_of_the_samples_draws():
    for name in ("inventory_data.csv", "winning_lottery_numbers.csv"):
        table = pd.read_csv(ROOT / name)
        kinds = describe(table)
        for measure in [c for c, k in kinds.items() if k in ("number", "list")]:
            for group in [c for c, k in kinds.items() if k in ("date", "category")] + [SPREAD]:
                data, chart, _ = summarise(table, kinds, measure, group)
                assert draw(data, chart, measure).data
                assert dashboard.headline(data, chart, measure)


def test_awkward_columns():
    assert column_kind("x", pd.Series([None, None])) == "empty"
    assert column_kind("paid", pd.Series([True, False])) == "category"
    assert column_kind("review", pd.Series(["A long comment about the product, number one", "Another long comment, this time about delivery"])) == "text"
    assert column_kind("note", pd.Series([f"free text {i} here" for i in range(50)])) == "text"


def test_uploads():
    assert read_upload(upload("name,n\nZoë,1\n", "cp1252"))["name"][0] == "Zoë"
    with pytest.raises(ValueError):
        read_upload(upload("a,b\n"))


def test_file_without_numbers_still_shows():
    data = pd.DataFrame({"name": ["Ann", "Bo"]}).to_json(orient="split")
    assert dashboard.show_table(data)[1] is None
    assert dashboard.show_chart(None, None, "mean", data)[0] == "No numbers to chart"
