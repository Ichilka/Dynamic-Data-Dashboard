"""Dynamic Data Dashboard: drop in a CSV and get a chart that suits it."""
import json
from pathlib import Path

import pandas as pd
from dash import Dash, Input, Output, State, ctx, dcc, html, no_update

from analysis import SPREAD, choices, default_view, describe, draw, headline, read_upload, summarise

HERE = Path(__file__).parent
SAMPLES = {
    "sample-lottery": ("winning_lottery_numbers.csv", "Lottery draws"),
    "sample-inventory": ("inventory_data.csv", "Shop inventory"),
}
KIND_NAMES = {"id": "ID", "number": "Number", "date": "Date", "list": "List of numbers",
              "category": "Category", "text": "Text", "empty": "Empty"}

app = Dash(__name__, title="Dynamic Data Dashboard")


def picker(label, name, options=None, value=None):
    return html.Div([html.Label(label, htmlFor=name),
                     dcc.Dropdown(id=name, options=options or [], value=value, clearable=False, searchable=False)],
                    className="picker")


app.layout = html.Div(className="page", children=[
    dcc.Store(id="data"),
    html.Header([
        html.H1("Dynamic Data Dashboard"),
        html.Div(className="load", children=[
            *[html.Button(label, id=key, n_clicks=0) for key, (_, label) in SAMPLES.items()],
            dcc.Upload(html.Button("Open a CSV", className="primary"), id="upload", accept=".csv,text/csv", max_size=20_000_000),
        ]),
    ]),
    html.P(id="message", role="status"),
    html.Main(id="results", children=[
        html.Section(className="panel", children=[
            html.Div(className="pickers", children=[
                picker("Measure", "measure"), picker("Group by", "group"),
                picker("Show", "how", [{"label": "Average", "value": "mean"}, {"label": "Total", "value": "sum"}], "mean"),
            ]),
            html.H2(id="title"), html.P(id="headline"),
            dcc.Graph(id="chart", config={"displayModeBar": False}),
        ]),
        html.Div(className="lower", children=[
            html.Section([html.H2("Columns"), html.Div(id="columns")], className="panel"),
            html.Section([html.H2("First rows"), html.Div(id="rows")], className="panel"),
        ]),
    ]),
])


@app.callback(
    Output("data", "data"), Output("message", "children"),
    Input("upload", "contents"), *[Input(key, "n_clicks") for key in SAMPLES], State("upload", "filename"),
)
def load(contents, *rest):
    filename = rest[-1]
    try:
        if ctx.triggered_id == "upload" and contents:
            table, name = read_upload(contents), filename
        else:
            name = SAMPLES.get(ctx.triggered_id, SAMPLES["sample-lottery"])[0]
            table = pd.read_csv(HERE / name)
    except Exception as error:
        return no_update, f"Could not read {filename}. {error}"
    return table.to_json(orient="split", date_format="iso"), f"{name}, {len(table):,} rows and {len(table.columns)} columns"


def grid(header, rows):
    return html.Table([
        html.Thead(html.Tr([html.Th(str(name)) for name in header])),
        html.Tbody([html.Tr([html.Td(str(cell)) for cell in row]) for row in rows]),
    ])


def unpack(data):
    # Build the table from plain JSON, so pandas does not guess at dates again.
    table = pd.DataFrame(**json.loads(data))
    return table, describe(table)


@app.callback(
    Output("measure", "options"), Output("measure", "value"), Output("group", "options"), Output("group", "value"),
    Output("columns", "children"), Output("rows", "children"), Input("data", "data"), prevent_initial_call=True,
)
def show_table(data):
    table, kinds = unpack(data)
    measures, groups = choices(kinds)
    measure, group = default_view(kinds)
    listing = grid(["Name", "Read as", "Different values"],
                   [[c, KIND_NAMES[k], f"{table[c].nunique():,}"] for c, k in kinds.items()])
    preview = grid(table.columns, table.convert_dtypes().head(8).astype("string").fillna("").to_numpy().tolist())
    return measures, measure, groups + [SPREAD], group, listing, preview


@app.callback(
    Output("title", "children"), Output("headline", "children"), Output("chart", "figure"),
    Output("group", "disabled"), Output("how", "disabled"),
    Input("measure", "value"), Input("group", "value"), Input("how", "value"), State("data", "data"),
    prevent_initial_call=True,
)
def show_chart(measure, group, how, data):
    if not data:
        return no_update
    table, kinds = unpack(data)
    if measure not in kinds or (group != SPREAD and group not in kinds):
        empty = pd.DataFrame({"label": [], "value": []})
        return "No numbers to chart", "This file has no number columns, but you can still read it below.", draw(empty, "line", ""), True, True
    summary, chart, title = summarise(table, kinds, measure, group, how)
    is_list = kinds[measure] == "list"
    return title, headline(summary, chart, measure), draw(summary, chart, measure), is_list, chart == "spread"


if __name__ == "__main__":
    app.run()
