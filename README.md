# Simple Data Analytics App

A lightweight Streamlit app for quick exploratory data analysis (EDA): upload CSV/Excel, filter, pivot, chart, and download results.

## Features
- Upload CSV or Excel files
- Automatic data profiling (shape, types, missing values)
- Interactive filters for categorical, numeric, and date columns
- Pivot table builder (sum/mean/count/min/max)
- Charts: histogram, scatter, box plot, and time series line
- Download filtered data and pivot table as CSV
- Sample dataset included

## Quickstart

```bash
# 1) Create and activate a virtual environment (recommended)
python3 -m venv .venv
source .venv/bin/activate

# 2) Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# 3) Run the app
streamlit run app.py
```

Then open the URL printed in the terminal (usually `http://localhost:8501`).

## Usage
- Upload a CSV/XLSX from the sidebar, or select "Use sample dataset".
- Apply filters in the Filters section.
- Build a pivot table in the Pivot section.
- Explore charts in the Charts section.
- Download results from the Downloads section.

## Notes
- Excel files require `openpyxl` (already included).
- For very large files, consider downsampling prior to upload for performance.