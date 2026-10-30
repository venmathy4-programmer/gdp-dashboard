import math
from pathlib import Path

import pandas as pd
import streamlit as st

DATA_FILE = Path(__file__).resolve().parent / "data" / "gdp_data.csv"

st.set_page_config(
    page_title="GDP Dashboard",
    page_icon=":earth_americas:",
    layout="wide",
)


@st.cache_data
def load_gdp_data() -> pd.DataFrame:
    """Load and reshape the World Bank GDP dataset for use in the app."""
    df = pd.read_csv(DATA_FILE)

    if "Country Code" not in df.columns:
        raise ValueError("The GDP CSV file does not include a Country Code column.")

    year_columns = [col for col in df.columns if str(col).isdigit()]
    if not year_columns:
        raise ValueError("No year columns were found in the GDP CSV file.")

    selected_columns = ["Country Name", "Country Code", *year_columns]
    long_df = df[selected_columns].copy()
    long_df = long_df.melt(
        id_vars=["Country Name", "Country Code"],
        var_name="Year",
        value_name="GDP",
    )

    long_df["Year"] = pd.to_numeric(long_df["Year"], errors="coerce")
    long_df["GDP"] = pd.to_numeric(long_df["GDP"], errors="coerce")

    long_df = long_df.dropna(subset=["Year", "GDP"]).copy()
    long_df = long_df.sort_values(["Country Code", "Year"]).reset_index(drop=True)
    return long_df


@st.cache_data
def get_country_names() -> pd.DataFrame:
    return load_gdp_data()[["Country Code", "Country Name"]].drop_duplicates()


def format_billion(value: float) -> str:
    """Return a compact human-friendly GDP value in billions."""
    if pd.isna(value):
        return "n/a"
    return f"{value / 1_000_000_000:,.2f}B"


# Load data
try:
    gdp_df = load_gdp_data()
except Exception as exc:  # pragma: no cover - surfaced in the Streamlit UI
    st.error(f"Unable to load GDP data: {exc}")
    st.stop()

country_lookup = get_country_names().drop_duplicates().set_index("Country Code")["Country Name"]
all_country_codes = sorted(gdp_df["Country Code"].unique())
min_year = int(gdp_df["Year"].min())
max_year = int(gdp_df["Year"].max())

st.title(":earth_americas: GDP dashboard")
st.caption("Explore GDP trends across countries using World Bank open data.")

with st.sidebar:
    st.header("Filters")
    year_range = st.slider(
        "Which years are you interested in?",
        min_value=min_year,
        max_value=max_year,
        value=(min_year, max_year),
    )
    selected_countries = st.multiselect(
        "Which countries would you like to view?",
        all_country_codes,
        default=["DEU", "FRA", "GBR", "BRA", "MEX", "JPN"],
    )

    st.markdown("---")
    st.caption("Source: World Bank Open Data")

if not selected_countries:
    st.warning("Please select at least one country to compare.")
    st.stop()

filtered_df = gdp_df[
    gdp_df["Country Code"].isin(selected_countries)
    & (gdp_df["Year"] >= year_range[0])
    & (gdp_df["Year"] <= year_range[1])
].copy()

if filtered_df.empty:
    st.warning("No GDP data is available for the selected filters.")
    st.stop()

start_year, end_year = year_range
start_data = filtered_df[filtered_df["Year"] == start_year].copy()
end_data = filtered_df[filtered_df["Year"] == end_year].copy()

start_data = start_data[["Country Code", "GDP"]].rename(columns={"GDP": "GDP_start"})
end_data = end_data[["Country Code", "GDP"]].rename(columns={"GDP": "GDP_end"})

comparison = start_data.merge(end_data, on="Country Code", how="outer")
comparison["Country Name"] = comparison["Country Code"].map(country_lookup)
comparison["Growth"] = comparison.apply(
    lambda row: (row["GDP_end"] / row["GDP_start"]) if pd.notna(row["GDP_start"]) and row["GDP_start"] not in (0, None) and pd.notna(row["GDP_end"]) else math.nan,
    axis=1,
)
comparison = comparison.dropna(subset=["GDP_end"]).copy()

if not comparison.empty:
    strongest_growth = comparison.sort_values("Growth", ascending=False).iloc[0]
    total_gdp_end = comparison["GDP_end"].sum()
    avg_gdp_end = comparison["GDP_end"].mean()
else:
    strongest_growth = None
    total_gdp_end = 0
    avg_gdp_end = 0

col1, col2, col3, col4 = st.columns(4)
col1.metric("Selected countries", len(selected_countries))
col2.metric("Average GDP", format_billion(avg_gdp_end))
if strongest_growth is not None:
    col3.metric(
        "Fastest growth",
        f"{strongest_growth['Country Code']} {strongest_growth['Growth']:.2f}x",
    )
else:
    col3.metric("Fastest growth", "n/a")
col4.metric("Total GDP", format_billion(total_gdp_end))

st.subheader(f"GDP over time ({start_year} to {end_year})")
line_chart_data = filtered_df.pivot(index="Year", columns="Country Code", values="GDP")
st.line_chart(line_chart_data)

st.subheader(f"GDP in {end_year}")
end_chart_data = end_data.set_index("Country Code")["GDP_end"].sort_values(ascending=False)
st.bar_chart(end_chart_data)

st.subheader("Country detail")
summary_table = comparison[["Country Code", "Country Name", "GDP_start", "GDP_end", "Growth"]].copy()
summary_table["GDP_start"] = summary_table["GDP_start"].map(lambda x: format_billion(x) if pd.notna(x) else "n/a")
summary_table["GDP_end"] = summary_table["GDP_end"].map(lambda x: format_billion(x) if pd.notna(x) else "n/a")
summary_table["Growth"] = summary_table["Growth"].map(lambda x: f"{x:.2f}x" if pd.notna(x) else "n/a")
st.dataframe(summary_table, use_container_width=True, hide_index=True)

st.caption("Dashboard built as a polished Streamlit GDP explorer using the included dataset.")
