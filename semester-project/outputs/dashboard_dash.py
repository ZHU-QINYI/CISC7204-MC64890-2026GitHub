"""Standalone Dash dashboard for the Macao trade-property project (Module 04).

Run from the project root:  python outputs/dashboard_dash.py
Then open http://127.0.0.1:8050 in a browser.
"""
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
from dash import Dash, dcc, html, Input, Output, callback

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "outputs" / "tables" / "analysis_hpi.csv"

df = pd.read_csv(DATA)
df["quarter"] = pd.PeriodIndex(df["quarter"], freq="Q")
df = df.set_index("quarter").sort_index()

PROXIES = ["goods_exports", "gaming_exports", "visitors"]
LABEL = {
    "hpi": "Residential price index",
    "goods_exports": "Goods exports",
    "gaming_exports": "Gaming service exports",
    "visitors": "Visitor arrivals",
}
COL = {
    "hpi": "#172F51", "goods_exports": "#287F8E",
    "gaming_exports": "#D76B48", "visitors": "#8661A1",
}

app = Dash(__name__)
app.title = "Macao Trade & Property Dashboard"

app.layout = html.Div([
    html.H3("Macao: trade structure and residential property prices"),
    html.Div([
        html.Label("Trade / service proxy:"),
        dcc.Dropdown(
            id="proxy-picker",
            options=[{"label": LABEL[p], "value": p} for p in PROXIES],
            value="gaming_exports", clearable=False, style={"width": "60%"},
        ),
    ], style={"width": "48%", "display": "inline-block"}),
    dcc.Graph(id="trend-graph"),
    html.Div(
        "Data: DSEC Macao quarterly series, reconstructed in the project notebook.",
        style={"color": "gray", "fontSize": 12},
    ),
])


@callback(Output("trend-graph", "figure"), Input("proxy-picker", "value"))
def update_graph(proxy):
    x = df.index.to_timestamp()
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=x, y=100 * df["hpi"] / df["hpi"].iloc[0], name=LABEL["hpi"],
        line=dict(color=COL["hpi"], width=3)))
    fig.add_trace(go.Scatter(
        x=x, y=100 * df[proxy] / df[proxy].iloc[0], name=LABEL[proxy],
        line=dict(color=COL[proxy], width=2)))
    fig.update_layout(
        template="plotly_white",
        yaxis_title="Rebased to first quarter = 100 (display only)",
        xaxis_title="Calendar quarter",
        legend=dict(orientation="h"),
    )
    return fig


if __name__ == "__main__":
    app.run(debug=False)
