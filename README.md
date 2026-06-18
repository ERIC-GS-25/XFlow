# XFlow

Enterprise Transaction Validation Platform built with Python and Streamlit.

XFlow provides a premium SaaS-style interface for implementation engineers, operations teams, data teams, and business analysts who need to validate transaction datasets, inspect quality issues, and export clean or invalid records for downstream workflows.

## Features

- Premium dark Streamlit UI with custom CSS, glass cards, KPI dashboards, analytics tabs, and export center.
- Vectorized Pandas validation engine for transaction and customer-style datasets.
- Friendly handling for missing columns, empty uploads, malformed CSV files, corrupted XLSX files, and unexpected schemas.
- Analytics dashboard with validation metrics, error breakdowns, payment distribution, country distribution, and executive insights.
- Export center for clean data CSV, chunked clean data ZIP, invalid records CSV, and validation report TXT.
- Built-in sample dataset generator with valid records, invalid phones, invalid dates, invalid payment modes, duplicate order IDs, and missing values.

## Expected Transaction Columns

XFlow accepts CSV or XLSX files with these transaction columns:

```text
order_id
product_id
product_name
amount
payment_mode
phone_number
country_code
transaction_date
```

Additional columns are preserved. Missing expected columns are injected as empty columns by the validation engine so the app does not crash.

## Validation Coverage

- Phone numbers by country: India and United States use 10 digits, Singapore uses 8 digits.
- Dates are parsed with Pandas using tolerant coercion.
- Payment modes are checked against UPI, CARD, NETBANKING, WALLET, and CASH.
- Missing values are detected for critical fields.
- Duplicate order IDs are flagged.
- Every invalid record keeps a `validation_errors` column for audit and remediation.

## Local Setup

Create and activate a virtual environment, then install dependencies:

```bash
pip install -r requirements.txt
```

Run the application:

```bash
streamlit run app.py
```

## Streamlit Cloud Deployment

1. Push this project to GitHub.
2. In Streamlit Cloud, create a new app from the repository.
3. Set the main file path to `app.py`.
4. Deploy. Streamlit Cloud will install dependencies from `requirements.txt`.

## Export Behavior

- Clean data downloads as `xflow_clean_data.csv` when the clean dataset fits the configured chunk size.
- Clean data downloads as `xflow_clean_data.zip` when multiple chunks are required.
- Invalid data downloads as `xflow_invalid_data.csv`.
- Validation reports download as `xflow_validation_report.txt`.

## Project Structure

```text
app.py             Streamlit app orchestration and upload/export UI
ui_components.py   Shared UI components and CSS loader
style.css          Enterprise dark theme and Streamlit overrides
validation.py      Existing validation engine
analytics.py       Analytics dashboard and executive insights
export.py          Sample data, CSV conversion, ZIP chunking, reports
requirements.txt   Streamlit Cloud dependencies
```

## Troubleshooting

- Empty upload: export the source file again with headers and at least one data row.
- Malformed CSV: check delimiters, quotes, embedded line breaks, and encoding.
- Excel upload error: confirm the file is a valid `.xlsx` workbook and `openpyxl` is installed.
- Missing columns: XFlow injects expected columns automatically and shows a warning in the UI.
- No clean data export: all records failed validation, so use the invalid CSV to review issues.
