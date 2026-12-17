# Airtel Customer Care and Retention Capstone

**Project status:** Part A is implemented and tested. Parts B, C, D and E are yet to be completed.

This project uses synthetic data provided for the assignment. It does not contain real Airtel customer information.

## 1. Project Objective

The aim of this project is to build a customer care and retention system using data analysis and machine learning.

The project covers data collection, data cleaning, database management, customer support analysis, churn prediction and a customer care assistant.

The main goal is to understand customer behaviour, identify customers who may leave the service and improve customer support.

## 2. Files Provided with the Assignment

The following four Python files were provided with the assignment. They have been kept unchanged.

- `generate_data.py` creates the sample datasets used in the project.
- `mock_api.py` provides a simulated API for fetching support tickets.
- `mock_llm.py` provides a simulated language model and embedding system for Part E.
- `run_queries.py` runs the required SQL queries for Part B.

## 3. Environment Setup

The project uses Python 3.12 or newer.

First, create and activate a virtual environment.

```bash
python -m venv .venv
```

For Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install the required packages:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 4. Running the Project

Run the following commands from the main project folder.

```bash
python generate_data.py
python part_a_ingest.py
python part_a_clean.py
pytest -q tests/test_part_a.py
```

These commands generate the source data, fetch support tickets, clean the datasets and run the Part A tests.

Commands for Parts B to E will be added after those parts are implemented.

## 5. Part A – Data Ingestion, Validation and Cleaning

Part A focuses on collecting the support ticket data, checking the quality of the raw datasets and preparing clean data for further analysis.

### 5.1 Implementation

Three main Python files were created for Part A.

- `part_a_ingest.py` fetches support tickets from the simulated API. It handles pagination, retries requests after HTTP 429 errors and timeouts, removes duplicate tickets and saves an ingestion report.
- `schema_check.py` checks records against the schema given in the assignment. It checks required fields, data types, allowed values and valid ranges.
- `part_a_clean.py` performs data quality checks, cleans subscriber data, processes tickets and usage records, handles missing values and saves the final outputs.

### 5.2 Data Ingestion Results

The ticket data was fetched through the simulated API.

A total of 3,594 ticket records were fetched. After removing duplicates, 3,582 unique tickets remained.

During ingestion:

- 12 duplicate tickets were removed.
- 83 API calls were made.
- 72 pages contained data.
- 9 HTTP 429 responses were handled.
- 1 timeout was handled.
- The total simulated waiting time was 19 seconds.
- A missing authentication test returned HTTP 401.
- The authentication failure was not retried.

The ingestion results are saved in `outputs/ingest_report.json`.

### 5.3 Data Quality Audit and Findings

The raw subscriber dataset contained 2,450 rows.

The audit identified the following issues:

- 30 exact duplicate rows were found.
- 20 additional repeated subscriber IDs were found after removing exact duplicates.
- 90 records had missing tenure values.
- 60 records had missing monthly charges.
- 25 records had missing support call values.
- 5 records had missing plan IDs.
- The raw data contained 13 different contract strings.
- The raw data contained 32 different city names or formats.
- 6 records had tenure outside the allowed range of 1 to 72 months.
- 8 records had zero or negative monthly charges.
- 90 records had billing total mismatches.
- 18 signup dates could not be parsed.
- 7 records contained unknown plan IDs.

Three findings are especially important for churn analysis.

**1. Contract inconsistency**

The raw data contained 13 different contract strings, and 1,136 records failed the allowed-contract schema check. Different spellings and formats can make the same contract type appear as separate categories. This can affect customer grouping and churn analysis.

**2. Missing and invalid tenure**

There were 90 records with missing tenure and 6 records outside the allowed range. Tenure is useful for understanding how long customers have stayed with the service. Incorrect values can affect the results of churn analysis.

**3. Incorrect monthly charges**

There were 60 missing monthly charge values and 8 non-positive values. The audit also found 90 billing total mismatches. Since monthly charges are an important customer feature, these records needed to be checked and handled before analysis.

The full audit results are saved in `outputs/audit_report.csv`.

### 5.4 Schema Validation Results

The raw subscriber data was checked using the validation rules provided in the assignment.

A total of 1,255 raw records had at least one schema violation.

After cleaning, the number of records with schema violations was reduced to zero.

The field-wise validation results are saved in `outputs/validation_report.csv`.

### 5.5 Cleaning Decisions

The following steps were used to clean the data.

**Duplicate removal**

First, 30 exact duplicate subscriber rows were removed.

After that, repeated subscriber IDs were checked using the `last_updated` field. The latest available record was retained, and 20 additional duplicate records were removed.

**Handling missing and invalid values**

Missing tenure values were filled using the median tenure.

Missing support call values were filled using the median support call count.

Missing monthly charges were filled using the median monthly charge for the corresponding plan.

Records with missing or unknown plan IDs were rejected because assigning a plan without reliable information could introduce incorrect data.

**Data normalization**

Text fields were standardized to make the data consistent.

Contract names and city names were cleaned. Phone numbers were converted to digits only, keeping the last 10 digits.

**Data quality flags**

Flags were added to identify records where values had been imputed.

Additional flags were added for invalid signup dates and billing total mismatches. This helps keep track of records that needed special handling during cleaning.

**Cleaning related datasets**

The support ticket and monthly usage datasets were also cleaned. Records that could not be linked to valid subscribers were removed.

Rejected records were saved separately so that they could be checked later.

### 5.6 Final Clean Dataset

After cleaning, the final subscriber dataset contained 2,388 rows and 19 columns.

Other results:

- 331 subscribers were marked as churned.
- 1,059 subscribers had autopay enabled.
- All 2,388 subscriber IDs were unique.
- All 2,388 phone numbers were unique and contained 10 digits.
- The cleaned data contained 8 cities.
- Contract values were standardized into `month-to-month`, `one-year` and `two-year`.

The final support ticket dataset contained 3,568 records, including 76 open tickets.

The monthly usage dataset contained 14,328 records.

A total of 98 records were rejected:

- 12 subscriber records.
- 14 ticket records.
- 72 monthly usage records.

The cleaned subscriber data has no missing values except for the legitimate empty `cancellation_reason` field and 18 unparseable `signup_date` values.

The cleaned datasets are saved inside `data/clean/`.

The cleaning details are saved in `outputs/clean_log.json`, and rejected records are saved in `outputs/rejected_rows.csv`.

### 5.7 Reproducibility Check

To check whether the cleaning process gives consistent results, the cleaning script was run twice using the same input data.

The SHA-256 hash of the cleaned subscriber file was calculated after each run.

Both runs produced the same hash:

`45f820bf700b1b3e275ecadc8ef9cb3a7d402b99b164ec3e9ebd74bd51a7e7a5`

This confirms that the cleaning process produced the same output in both runs.

The hash results are available in `outputs/clean_log.json`.

### 5.8 Imputation Experiment

An experiment was performed to find which method gives the most accurate estimates for missing monthly charges.

A seeded sample of 200 originally valid monthly charge values was selected. These values were hidden and then estimated using three methods:

- Global mean imputation: MAE of INR 194.38.
- Global median imputation: MAE of INR 187.15.
- Plan median imputation: MAE of INR 50.25.

MAE means Mean Absolute Error. A lower MAE means that the estimated values are closer to the original values.

**Plan median was selected as the final method** because it gave the lowest error.

Compared with plan median, global median had INR 136.90 higher MAE, while global mean had INR 144.13 higher MAE.

This result suggests that monthly charges vary across different plans. Using the median of each plan gives better estimates than using one common value for all customers.

A global mean or median could still be useful if plan information is missing or unreliable, if there are too few records in a plan to calculate a stable median, or if monthly charges are similar across all plans.

The experiment results are saved in `outputs/imputation_experiment.csv`.

## 6. Part A Required Outputs

The following files are generated by the Part A implementation:

- `data/clean/subscribers.csv`
- `data/clean/tickets.csv`
- `data/clean/monthly_usage.csv`
- `outputs/ingest_report.json`
- `outputs/audit_report.csv`
- `outputs/validation_report.csv`
- `outputs/rejected_rows.csv`
- `outputs/clean_log.json`
- `outputs/imputation_experiment.csv`

## 7. Part A Testing

Automated tests were added in `tests/test_part_a.py`.

The tests check the ingestion results, schema validation, cleaning results, validation counts and audit results.

The test command is:

```bash
pytest -q tests/test_part_a.py
```

**Test result: 5 passed.**

All five tests passed successfully in the local project environment.

## 8. Remaining Project Parts

Part A is implemented and tested.

The remaining parts have not yet been completed:

- **Part B:** Database setup and SQL analysis.
- **Part C:** Customer support analysis and reporting.
- **Part D:** Churn prediction and model evaluation.
- **Part E:** Customer care assistant.

Their implementation and results will be added to this README as the project progresses.

## 9. Reproducibility Notes

- The four Python files supplied with the assignment have been kept unchanged.
- Generated source data should not be edited manually.
- Results should be calculated by running the scripts rather than hardcoding values.
- Keep passwords, API keys and other secrets out of Git.
- Run all commands from the main project folder.
- Generated reports and experiment results should be saved in the `outputs/` folder.## Part B — Relational database and SQL answers (18 marks)

Part B takes the clean files from Part A and stores them in one SQLite database. The database uses primary keys, foreign keys, unique rules and default values to protect the data. Nine SQL queries answer the assignment's business questions. Selected results are checked again using pandas and DuckDB.

### Files created for Part B

- `schema.sql` defines the five database tables and their relationships.
- `build_db.py` creates `data/care.db`, loads the Part A clean files, records table counts and tests the database rules.
- `queries.sql` contains the nine named SQL queries.
- `run_queries.py` is the supplied runner. It executes each named query and saves its result as a CSV file.
- `part_b_reconcile.py` recalculates selected results with pandas and DuckDB, records the q01 unpaged count and compares query runtimes.
- `tests/test_part_b.py` checks the database counts, constraint results, query outputs, feature table and reconciliation reports.

### Database tables

The database contains `plans`, `subscribers`, `agents`, `tickets` and `monthly_usage`. Each table has a primary key. Monthly usage uses the combined subscriber ID and month as its key. Foreign keys connect subscribers to plans, tickets to subscribers and agents, and usage to subscribers.

Subscriber phone numbers and plan names must be unique. The database also supplies `India` as the default country and `0` as the default support-call count. Autopay is stored as 1 for Yes and 0 for No. Foreign-key checking is enabled on database connections.

The database contains 8 plans, 2,388 subscribers, 30 agents, 3,568 tickets and 14,328 monthly usage rows. These counts are recorded in `outputs/db_counts.csv`.

### Constraint checks

Five invalid inserts were attempted and correctly rejected by SQLite:

- `fk_unknown_plan`: prevents a subscriber from referring to a plan that does not exist.
- `pk_duplicate`: prevents the same subscriber ID from being stored twice.
- `unique_phone`: prevents two subscribers from sharing the same phone number.
- `not_null_name`: prevents a subscriber record from being saved without a name.
- `fk_unknown_subscriber`: prevents a ticket from referring to a subscriber who does not exist.

A sixth test inserted a subscriber without country or support-call values. SQLite supplied `India` and `0`. All test inserts were rolled back so they did not change the real table counts. Results are saved in `outputs/constraint_tests.csv`.

### Nine SQL questions

The queries demonstrate filtering, grouping, joins, set operations, common table expressions and window functions. They cover subscriber filtering, plan summaries, plans with no subscribers, idle agents, billing/router ticket overlap, slow billing resolution, top subscribers by city, monthly usage trends and the final subscriber feature table.

The query results are saved as `outputs/sql_q01_filter.csv` through `outputs/sql_q09_features.csv`. The q09 result is also saved as `outputs/subscriber_features.csv` for Part D. It has one row per subscriber and the exact 15 columns required by the assignment.

### Reconciliation and performance comparison

`part_b_reconcile.py` independently recalculates q02, q03, q05, q07 and q08 using pandas. It also recalculates q07 using DuckDB. The SQL and alternative results are compared with a tolerance of `0.01 + 1e-9`. A one-cent difference can happen on exact halfway values because SQLite and pandas use different rounding rules.

The full q01 filter, before its LIMIT and OFFSET, returns 31 rows. This count is saved in `outputs/q01_unpaged_rows.txt`.

The script benchmarks q07 and q08 in SQLite, pandas and DuckDB. Actual timings are recorded in `outputs/engine_comparison.csv`. These timings are measured on this small assignment dataset, so they should not be treated as a reliable prediction of performance on 100 million rows. For a large nightly analytical job, DuckDB is the preferred choice because it is designed for analytical scans and aggregations. SQLite is suitable for this small local relational database, while pandas is useful for flexible in-memory analysis when the data fits in memory.

### README answers — Part B

**B-1. Engine and set-operation trade-off:** `outputs/engine_comparison.csv` contains the measured seconds for q07 and q08 in all three engines. These are small-data measurements, not a 100-million-row benchmark. For a nightly job on 100 million rows, DuckDB is the preferred analytical engine; SQLite is best suited to the compact local database in this assignment, and pandas is convenient for in-memory analysis when memory is sufficient. In q05, `UNION ALL` counts 1,501 rows because it keeps duplicates, while `UNION` counts 1,261 distinct subscriber IDs. Use `UNION ALL` when every occurrence matters; use `UNION` when duplicate IDs should be removed.

**B-2. Why the five constraints matter:** The foreign key on plan ID prevents subscribers from being assigned to a plan that does not exist. The primary key prevents duplicate subscriber IDs. The unique phone rule prevents one phone number from being assigned to multiple subscribers. The NOT NULL name rule prevents incomplete subscriber identities. The ticket-to-subscriber foreign key prevents tickets from becoming disconnected from a valid subscriber. Without these checks, counts, customer histories and later analysis could be wrong or incomplete.

### How to run Part B

Run these commands from the repository root after Part A has produced the clean CSV files:

```powershell
python build_db.py
python run_queries.py
python part_b_reconcile.py
pytest -q tests/test_part_b.py
```

Part B should only be marked complete after all six reconciliation rows show `match = True`, the q01 unpaged count is 31, the required output files exist and the Part B tests pass.

