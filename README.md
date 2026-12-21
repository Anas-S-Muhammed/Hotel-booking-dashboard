# Hotel Booking Analytics — CCS3133 development prototype

This runnable reference prototype supports learning and team implementation. The question paper prohibits copying and pasting AI-generated work. Do not submit this prototype unchanged; your team should implement and explain its own work, verify the charts, and document actual evaluation results. The final academic report is intentionally not included.

## Local setup (Windows, VS Code terminal / Command Prompt)

1. Extract the ZIP. Open the `hotel-booking-dashboard` folder in VS Code.
2. Open a terminal in that folder. Use Python 3.11 or 3.12 and run:

```bat
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py
```

Open `http://localhost:8501` if the browser does not open automatically. No database, API key or cloud account is needed. For macOS/Linux, use `python3 -m venv .venv`, then `.venv/bin/python -m pip install -r requirements.txt` and `.venv/bin/python -m streamlit run app.py`.

## Structure

- `app.py`: navigation, filters, KPI presentation, chart layout and export.
- `analytics.py`: dataset loading, filtering, grouping, calculations and chart functions.
- `data/hotel_bookings_clean.csv`: team-provided dataset, unchanged.
- `documentation/`: team-provided audit workbook, data dictionary and verification notes.
- `tests/`: analytics and chart serialization tests.
- `.streamlit/config.toml`: visual theme.

## Features

Six sections: Executive Overview, Booking Demand, Cancellation Analysis, Revenue and Pricing, Customer Analysis, and Data Quality. The five analytics sections each display six chart panels, including bar, line, donut, histogram (preaggregated intervals), box, scatter, heatmap and choropleth. Some panels intentionally repeat key metrics across related sections. All analytical panels respond to shared filters; fixed audit tables remain clearly labeled as baseline documentation. Seven categorical filters and two optional data-quality toggles are provided, plus a reset. CSV export requires an explicit checkbox to avoid unnecessary large exports on each rerun.

## Definitions and caveats

- A booking is one valid record, not a verified unique reservation. `booking_id` is a generated surrogate key.
- Cancellation rate = canceled records / matching records × 100. ADR = mean of the recorded average daily rate including zero values.
- Gross value = sum of estimated gross booking value; estimated realized value = gross value of non-canceled records; canceled booking value = gross value of canceled records. These are estimated room values, not verified payments or net losses. EUR is assumed as in the handover report.
- Dates refer to arrival dates, not creation dates. 2015 and 2017 are partial calendar years.
- Identical records are not proven invalid; use the optional duplicate-exclusion view to evaluate sensitivity.
- Correlations and segment rates are associations, not causes. Scatter points are a deterministic sample of up to 4,000 matching records. Box plots use exact quartiles and Tukey whiskers without individual outlier markers.
- A map omits unknown country codes and may require the browser to load Plotly geographical assets over the network. The country bar chart remains available.

## Verification

Optional automated tests (after installation):

```bat
.venv\Scripts\python.exe -m pip install pytest
.venv\Scripts\python.exe -m pytest -q
```

Read `documentation/TEST_RESULTS.md` for actual test results and the browser checklist. Complete the browser checklist before documenting the evaluation in your own report. The reference implementation has not been launched inside Streamlit in the authoring environment because Streamlit could not be installed there.

## Diagrams

### System architecture

```mermaid
flowchart LR
    CSV[("hotel_bookings_clean.csv")] --> LOAD["analytics.load_data<br/>types and memory downcast"]
    XLS[("Audit workbook<br/>documentation/")] --> APP
    subgraph Core["analytics.py"]
        LOAD --> FILT["filter_data"]
        FILT --> KPI["kpis"]
        FILT --> GRP["group / monthly / sensitivity"]
        GRP --> CH["Plotly chart builders"]
    end
    subgraph UI["app.py (Streamlit)"]
        APP["Navigation, filters, KPI cards"]
    end
    APP --> FILT
    KPI --> APP
    CH --> APP
    APP --> EXP["Opt-in CSV export"]
```

### Data and interaction flow

```mermaid
flowchart TD
    A["User opens a section"] --> B["Cached dataset loaded once"]
    B --> C["Apply 7 categorical filters<br/>and 2 data-quality toggles"]
    C --> D["Compute KPIs vs baseline"]
    C --> E["Aggregate by hotel, month, segment"]
    E --> F["Render six chart panels"]
    D --> G["Show KPI cards with deltas"]
    F --> H{"Export ticked?"}
    H -- yes --> I["Download filtered CSV"]
    H -- no --> J["Wait for next filter change"]
```

### Module and function diagram

```mermaid
classDiagram
    class analytics {
        +load_data(path) DataFrame
        +filter_data(df, choices, dedup, standard) DataFrame
        +kpis(df) dict
        +group(df, keys) DataFrame
        +monthly(df) DataFrame
        +sensitivity(df) DataFrame
        +style(fig, title, percent) Figure
        +time_chart(df, field) Figure
    }
    class app {
        +cached_data() DataFrame
        +read_audit(sheet) DataFrame
        +csv_export(df) bytes
        +baseline_kpis() dict
        +reset()
        +metrics()
    }
    app ..> analytics : uses
```
