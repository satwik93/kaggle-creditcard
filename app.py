import io
import sys
from typing import List, Optional

import numpy as np
import pandas as pd
import streamlit as st
import altair as alt


st.set_page_config(page_title="Simple Data Analytics App", layout="wide")
st.title("Simple Data Analytics App")
st.caption("Upload data, explore, filter, pivot, chart, and download.")


# ---------------
# Utilities
# ---------------

def _memory_usage_megabytes(df: pd.DataFrame) -> float:
    return float(df.memory_usage(deep=True).sum()) / (1024 ** 2)


def _infer_datetime_columns(df: pd.DataFrame) -> List[str]:
    datetime_cols: List[str] = df.select_dtypes(include=["datetime64[ns]", "datetime64[ns, tz]"]).columns.tolist()
    # Try to coerce object columns that look like datetimes
    for col in df.select_dtypes(include=["object"]).columns:
        if col in datetime_cols:
            continue
        sample = df[col].dropna().astype(str).head(50)
        if sample.empty:
            continue
        # Heuristic: if at least 40% of the sample parses as datetime, convert
        parsed = pd.to_datetime(sample, errors="coerce", infer_datetime_format=True)
        if parsed.notna().mean() >= 0.4:
            try:
                df[col] = pd.to_datetime(df[col], errors="coerce", infer_datetime_format=True)
                datetime_cols.append(col)
            except Exception:
                pass
    return datetime_cols


def _categorical_columns(df: pd.DataFrame) -> List[str]:
    return df.select_dtypes(include=["object", "category", "bool"]).columns.tolist()


def _numeric_columns(df: pd.DataFrame) -> List[str]:
    return df.select_dtypes(include=[np.number]).columns.tolist()


def _load_dataframe_from_file(file) -> pd.DataFrame:
    name: str = getattr(file, "name", "uploaded")
    if name.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(file)
    return pd.read_csv(file)


@st.cache_data(show_spinner=False)
def load_data(use_sample: bool, uploaded_file) -> Optional[pd.DataFrame]:
    try:
        if uploaded_file is not None and not use_sample:
            df = _load_dataframe_from_file(uploaded_file)
            return df
        # Fallback to bundled sample dataset
        df = pd.read_csv("data/sample_sales.csv")
        return df
    except Exception as exc:
        st.error(f"Failed to load data: {exc}")
        return None


# ---------------
# Sidebar: Data input
# ---------------
with st.sidebar:
    st.header("Data")
    uploaded = st.file_uploader("Upload CSV or Excel", type=["csv", "xlsx", "xls"], accept_multiple_files=False)
    use_sample_default = uploaded is None
    use_sample = st.checkbox("Use sample dataset", value=use_sample_default)

    st.markdown("---")
    st.caption("Tip: Use the sample to explore the app quickly.")


df = load_data(use_sample=use_sample, uploaded_file=uploaded)

if df is None or df.empty:
    st.info("Upload a file from the sidebar or select 'Use sample dataset'.")
    st.stop()

# Ensure datetimes are inferred where possible
_datetime_columns = _infer_datetime_columns(df)

# ---------------
# Overview / EDA
# ---------------
st.subheader("Data preview")
st.dataframe(df.head(1000), use_container_width=True)

num_rows, num_cols = df.shape
missing_total = int(df.isna().sum().sum())
mem_mb = _memory_usage_megabytes(df)

m1, m2, m3, m4 = st.columns(4)
with m1:
    st.metric("Rows", f"{num_rows:,}")
with m2:
    st.metric("Columns", f"{num_cols:,}")
with m3:
    st.metric("Missing values", f"{missing_total:,}")
with m4:
    st.metric("Memory", f"{mem_mb:.2f} MB")

with st.expander("Column summary", expanded=False):
    summary = pd.DataFrame({
        "dtype": df.dtypes.astype(str),
        "missing": df.isna().sum(),
        "unique": df.nunique(dropna=True)
    })
    st.dataframe(summary, use_container_width=True)


# ---------------
# Filters
# ---------------
st.subheader("Filters")
filtered = df.copy()

cat_cols = _categorical_columns(df)
num_cols = _numeric_columns(df)
date_cols = _datetime_columns

if not cat_cols and not num_cols and not date_cols:
    st.caption("No filterable columns detected.")
else:
    with st.container():
        if cat_cols:
            st.markdown("**Categorical**")
            cc1, cc2 = st.columns(2)
            for i, col in enumerate(cat_cols):
                options = sorted([x for x in df[col].dropna().unique().tolist()])
                default = options
                target_col = cc1 if i % 2 == 0 else cc2
                selected = target_col.multiselect(f"{col}", options=options, default=default)
                if selected and len(selected) < len(options):
                    filtered = filtered[filtered[col].isin(selected)]

        if num_cols:
            st.markdown("**Numeric**")
            nc1, nc2 = st.columns(2)
            for i, col in enumerate(num_cols):
                series = df[col].dropna()
                if series.empty:
                    continue
                min_val = float(np.floor(series.min()))
                max_val = float(np.ceil(series.max()))
                default = (min_val, max_val)
                target_col = nc1 if i % 2 == 0 else nc2
                selected = target_col.slider(f"{col}", min_value=min_val, max_value=max_val, value=default)
                lo, hi = selected
                filtered = filtered[(filtered[col] >= lo) & (filtered[col] <= hi)]

        if date_cols:
            st.markdown("**Date/Time**")
            dc1, dc2 = st.columns(2)
            for i, col in enumerate(date_cols):
                series = pd.to_datetime(df[col], errors="coerce").dropna()
                if series.empty:
                    continue
                min_dt = series.min().date()
                max_dt = series.max().date()
                target_col = dc1 if i % 2 == 0 else dc2
                selected = target_col.date_input(f"{col}", value=(min_dt, max_dt))
                if isinstance(selected, tuple) and len(selected) == 2:
                    start, end = selected
                    mask = (pd.to_datetime(filtered[col], errors="coerce").dt.date >= start) & \
                           (pd.to_datetime(filtered[col], errors="coerce").dt.date <= end)
                    filtered = filtered[mask]

st.success(f"Filtered rows: {len(filtered):,} of {len(df):,}")


# ---------------
# Pivot table
# ---------------
st.subheader("Pivot table")
with st.expander("Build a pivot table", expanded=False):
    index_cols = st.multiselect("Index (rows)", options=df.columns.tolist())
    column_col = st.selectbox("Columns (optional)", options=[None] + df.columns.tolist(), index=0)
    value_col = st.selectbox("Values (numeric)", options=[None] + _numeric_columns(df), index=0)
    aggfunc = st.selectbox("Aggregation", options=["sum", "mean", "count", "min", "max"], index=0)

    pivot_df = None
    if index_cols and value_col is not None:
        try:
            agg_map = {
                "sum": np.sum,
                "mean": np.mean,
                "count": "count",
                "min": np.min,
                "max": np.max,
            }
            pivot_df = pd.pivot_table(
                filtered,
                index=index_cols,
                columns=column_col if column_col is not None else None,
                values=value_col,
                aggfunc=agg_map[aggfunc],
                fill_value=0,
            )
            st.dataframe(pivot_df, use_container_width=True)
        except Exception as exc:
            st.error(f"Failed to build pivot table: {exc}")
    else:
        st.caption("Select at least an index and a numeric value to compute.")


# ---------------
# Charts
# ---------------
st.subheader("Charts")
chart_tab_names = ["Histogram", "Scatter", "Box", "Line/Time"]
t_hist, t_scatter, t_box, t_line = st.tabs(chart_tab_names)

with t_hist:
    num_options = _numeric_columns(filtered)
    if not num_options:
        st.caption("No numeric columns available.")
    else:
        col = st.selectbox("Column", options=num_options)
        bins = st.slider("Bins", 5, 60, 20)
        chart = alt.Chart(filtered).mark_bar().encode(
            x=alt.X(f"{col}:Q", bin=alt.Bin(maxbins=bins)),
            y=alt.Y("count()", title="Count"),
            tooltip=[col]
        ).properties(height=320)
        st.altair_chart(chart, use_container_width=True)

with t_scatter:
    num_options = _numeric_columns(filtered)
    cat_options = [None] + _categorical_columns(filtered)
    if len(num_options) < 2:
        st.caption("Need at least two numeric columns.")
    else:
        xcol = st.selectbox("X", options=num_options, index=0)
        ycol = st.selectbox("Y", options=num_options, index=1 if len(num_options) > 1 else 0)
        color = st.selectbox("Color (optional)", options=cat_options, index=0)
        enc = {
            "x": alt.X(f"{xcol}:Q"),
            "y": alt.Y(f"{ycol}:Q"),
            "tooltip": [xcol, ycol],
        }
        if color:
            enc["color"] = alt.Color(f"{color}:N")
        chart = alt.Chart(filtered).mark_circle(size=60, opacity=0.6).encode(**enc).properties(height=320)
        st.altair_chart(chart, use_container_width=True)

with t_box:
    num_options = _numeric_columns(filtered)
    cat_options = _categorical_columns(filtered)
    if not num_options or not cat_options:
        st.caption("Need a numeric column and a categorical column.")
    else:
        ycol = st.selectbox("Y (numeric)", options=num_options)
        xcol = st.selectbox("X (category)", options=cat_options)
        chart = alt.Chart(filtered).mark_boxplot(extent="min-max").encode(
            x=alt.X(f"{xcol}:N"),
            y=alt.Y(f"{ycol}:Q"),
            tooltip=[xcol, ycol]
        ).properties(height=320)
        st.altair_chart(chart, use_container_width=True)

with t_line:
    date_options = _datetime_columns
    num_options = _numeric_columns(filtered)
    cat_options = [None] + _categorical_columns(filtered)
    if not date_options or not num_options:
        st.caption("Need a datetime column and a numeric column.")
    else:
        tcol = st.selectbox("Time", options=date_options)
        ycol = st.selectbox("Y (numeric)", options=num_options)
        color = st.selectbox("Color (optional)", options=cat_options, index=0)
        df_line = filtered.copy()
        df_line[tcol] = pd.to_datetime(df_line[tcol], errors="coerce")
        df_line = df_line.dropna(subset=[tcol])
        enc = {
            "x": alt.X(f"{tcol}:T"),
            "y": alt.Y(f"{ycol}:Q"),
            "tooltip": [tcol, ycol],
        }
        if color:
            enc["color"] = alt.Color(f"{color}:N")
        chart = alt.Chart(df_line).mark_line().encode(**enc).properties(height=320)
        st.altair_chart(chart, use_container_width=True)


# ---------------
# Downloads
# ---------------
st.subheader("Downloads")
col_dl1, col_dl2 = st.columns(2)

with col_dl1:
    csv_bytes = filtered.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download filtered data (CSV)",
        data=csv_bytes,
        file_name="filtered_data.csv",
        mime="text/csv",
        use_container_width=True,
    )

with col_dl2:
    if 'pivot_df' in locals() and pivot_df is not None and isinstance(pivot_df, pd.DataFrame):
        pivot_csv = pivot_df.to_csv().encode("utf-8")
        st.download_button(
            label="Download pivot table (CSV)",
            data=pivot_csv,
            file_name="pivot_table.csv",
            mime="text/csv",
            use_container_width=True,
        )
    else:
        st.caption("Build a pivot to enable download.")


st.caption("Built with Streamlit, pandas, and Altair.")