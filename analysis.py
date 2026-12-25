"""Work out what each CSV column means, then pick a chart that suits it."""
import base64
import io
import re

import pandas as pd
import plotly.graph_objects as go

SPREAD = "How often each value appears"
NUMBER_LIST = re.compile(r"^\s*\d+(?:[ ,;-]+\d+)+\s*$")
ACCENT, NEUTRAL, GRID, TEXT = "#c2571a", "#b9bcc2", "#e8e9eb", "#525252"
MAX_BARS = 20


def read_upload(contents):
    """Turn the text Dash sends for an uploaded file into a table."""
    raw = base64.b64decode(contents.split(",", 1)[1])
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            table = pd.read_csv(io.StringIO(raw.decode(encoding)))
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("The file is not readable text.")
    if table.empty:
        raise ValueError("The file has no rows.")
    return table


def column_kind(name, values):
    """Return one of: empty, id, number, date, numbers in a list, category, text."""
    known = values.dropna()
    if known.empty:
        return "empty"
    is_id = re.search(r"(^|[ _])id$", str(name).strip(), re.I)
    if is_id and known.is_unique:
        return "id"
    if pd.api.types.is_bool_dtype(known):
        return "category"
    if pd.api.types.is_numeric_dtype(known):
        return "number"
    text = known.astype(str)
    # Dates first: 2025-01-10 would also look like a list of numbers.
    if text.str.contains(r"\d[/-]\d|\d{4}", regex=True).mean() > 0.9:
        if pd.to_datetime(text, errors="coerce", format="mixed").notna().mean() > 0.9:
            return "date"
    if text.str.match(NUMBER_LIST).mean() > 0.9:
        return "list"
    if text.str.len().mean() > 32 and known.is_unique:
        return "text"
    if known.nunique() <= max(MAX_BARS, len(known) * 0.05):
        return "category"
    return "text"


def describe(table):
    return {column: column_kind(column, table[column]) for column in table.columns}


def choices(kinds):
    """Columns worth measuring, and the ways they can be grouped."""
    measures = [c for c, k in kinds.items() if k in ("number", "list")]
    groups = [c for c, k in kinds.items() if k in ("date", "category")]
    return measures, groups


def default_view(kinds):
    measures, groups = choices(kinds)
    if not measures:
        return None, None
    lists = [m for m in measures if kinds[m] == "list"]
    if lists:
        return lists[0], SPREAD
    # A category compares things directly, so prefer it over a date.
    categories = [g for g in groups if kinds[g] == "category"]
    return measures[0], (categories or groups or [SPREAD])[0]


def summarise(table, kinds, measure, group, how="mean"):
    """Return (data, chart type, title). Data has two columns: label and value."""
    values = table[measure]
    if kinds[measure] == "list" or group == SPREAD:
        if kinds[measure] == "list":
            values = values.dropna().astype(str).str.findall(r"\d+").explode().astype(int)
        values = values.dropna()
        if kinds[measure] == "number" and values.nunique() > 80:
            counts = pd.cut(values, bins=20).value_counts().sort_index()
            data = pd.DataFrame({"label": [f"{b.left:,.4g} to {b.right:,.4g}" for b in counts.index],
                                 "value": counts.to_numpy()})
        else:
            counts = values.value_counts().sort_index()
            data = pd.DataFrame({"label": counts.index.astype(str), "value": counts.to_numpy()})
        return data, "spread", f"How often each value appears in {measure}"

    words = {"mean": "Average", "sum": "Total"}[how]
    if kinds[group] == "date":
        dates = pd.to_datetime(table[group].astype("string"), errors="coerce", format="mixed")
        frame = pd.DataFrame({"label": dates, "value": values}).dropna()
        per = ""
        if frame["label"].nunique() > 60:
            frame["label"] = frame["label"].dt.to_period("M").dt.to_timestamp()
            per = " by month"
        data = frame.groupby("label", as_index=False)["value"].agg(how)
        return data, "line", f"{words} {measure}{per or f' by {group}'}"

    frame = pd.DataFrame({"label": table[group].astype("string"), "value": values}).dropna()
    data = frame.groupby("label", as_index=False)["value"].agg(how).sort_values("value", ascending=False)
    title = f"{words} {measure} by {group}"
    if len(data) > MAX_BARS:
        data, title = data.head(MAX_BARS), f"{title}, top {MAX_BARS}"
    return data, "bar", title


def draw(data, chart, measure):
    """One accent marks the highest value. Everything else stays grey."""
    figure = go.Figure()
    if chart == "line":
        figure.add_scatter(x=data["label"], y=data["value"], mode="lines+markers" if len(data) < 40 else "lines",
                           line={"color": ACCENT, "width": 2})
    else:
        top = data["value"].max()
        colors = [ACCENT if value == top else NEUTRAL for value in data["value"]]
        if chart == "bar":
            figure.add_bar(x=data["value"], y=data["label"], orientation="h", marker_color=colors)
            figure.update_yaxes(autorange="reversed", type="category")
        else:
            figure.add_bar(x=data["label"], y=data["value"], marker_color=colors)
            figure.update_xaxes(type="category", nticks=24)
    figure.update_traces(hovertemplate="%{y}: %{x:,.4~g}<extra></extra>" if chart == "bar"
                         else "%{x}: %{y:,.4~g}<extra></extra>")
    figure.update_layout(
        margin={"l": 8, "r": 8, "t": 8, "b": 8}, height=360, bargap=0.25, showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Segoe UI, system-ui, sans-serif", "size": 13, "color": TEXT},
    )
    figure.update_xaxes(gridcolor=GRID, zeroline=False, automargin=True, showgrid=chart == "bar")
    figure.update_yaxes(gridcolor=GRID, zeroline=False, automargin=True, showgrid=chart != "bar")
    return figure


def tidy(value):
    """1,204 stays whole, 13.4567 becomes 13.46."""
    return f"{value:,.0f}" if float(value).is_integer() else f"{value:,.2f}"


def headline(data, chart, measure):
    """Say in words what the chart shows."""
    if data.empty:
        return "There is nothing to chart for this choice."
    high, low = data.loc[data["value"].idxmax()], data.loc[data["value"].idxmin()]
    if chart == "spread":
        return f"{high['label']} appears most often, {int(high['value']):,} times."
    if chart == "line":
        return f"Highest on {high['label']:%b %d, %Y} at {tidy(high['value'])}."
    if len(data) == 1:
        return f"{high['label']}: {tidy(high['value'])}."
    if len(data) == MAX_BARS:  # the list may be cut off, so do not claim a lowest
        return f"{high['label']} is highest at {tidy(high['value'])}."
    return f"{high['label']} is highest at {tidy(high['value'])}. {low['label']} is lowest at {tidy(low['value'])}."
