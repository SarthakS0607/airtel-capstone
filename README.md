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

## Part C — Statistical Analysis and Evidence (14 marks)

Part C studies how long support tickets take to get resolved and checks how reliable the conclusions are. Only closed tickets (tickets with a recorded `resolution_hours`) are used for the main analysis.

### Implementation

- `part_c_stats.py` calculates descriptive statistics, outliers, sample comparisons, bootstrap results, five hypothesis tests, city confidence intervals and Type I error/power simulations.
- `charts.py` contains three chart functions. Each function returns a Matplotlib figure and does not save an image.
- `tests/test_charts.py` checks the chart titles and required chart properties.

### Findings from the closed tickets

The analysis used 3,492 closed tickets. Average resolution time was 26.07 hours and the median was 21.9 hours. The sample standard deviation was 16.71 hours and the population standard deviation was 16.70 hours. The distribution was right-skewed (2.06), meaning a smaller number of tickets took much longer than most tickets. The first and third quartiles were 14.9 and 32.9 hours.

### Outlier review

The upper-outlier counts were 254 using the IQR multiplier 1.0, 160 using 1.5, 34 using 3.0, and 64 using an absolute z-score above 3. The 1.5 IQR rule is a practical middle option for manual review: it flags 160 tickets. The 1.0 rule is looser and sends 94 more tickets for review. The 3.0 rule is stricter and flags 126 fewer tickets, but may miss tickets that are unusually slow.

### Sampling and bootstrap

Three samples of about 400 tickets were compared. Simple random sampling had a mean error of about 0.49 hours and city TVD of 0.063. Stratified sampling by city had a mean error of about 1.36 hours and city TVD of 0.002. The convenience sample had a mean error of about 2.94 hours and city TVD of 0.828. This shows why a sample that is easy to collect may not represent the full ticket population.

The bootstrap used 500 samples of 50 tickets with replacement. The theoretical standard error was about 2.36 hours and the empirical standard deviation of sample means was within the required 2.2–2.6 range. The sample-mean distribution was less skewed than the original ticket-resolution distribution, illustrating the Central Limit Theorem.

### Hypothesis tests (C-1)

All tests use a 5% significance level. A result below 0.05 is treated as evidence against the null hypothesis; it does not prove a cause.

- **T1 — Average resolution time versus 24 hours.** H0: the mean is 24 hours. H1: it is different from 24 hours. A one-sample t-test is suitable because one group mean is compared with a fixed value. The result was about 7.30, so H0 was rejected. The average resolution time differs from 24 hours.
- **T2 — Weekday versus weekend.** H0: the two average resolution times are equal. H1: they differ. An independent two-sample test is suitable because weekday and weekend tickets are separate groups. The result was about -1.34 and the p-value was above 0.05, so H0 was not rejected. The data does not provide strong evidence of a difference.
- **T3 — Agent hours before versus after.** H0: the average before/after difference is zero. H1: it is not zero. A paired test is suitable because each agent has both a before and an after value. The result was about 4.82, so H0 was rejected. The paired agent measurements show a change.
- **T4 — Mean resolution time across four metro cities.** H0: all four city means are equal. H1: at least one city mean differs. One-way ANOVA is suitable because it compares means across more than two independent groups. The result was about 12.38, so H0 was rejected. At least one city has a different mean; this test alone does not identify which pair differs.
- **T5 — City and support channel.** H0: channel mix does not depend on city. H1: there is an association. A chi-square independence test is suitable because both variables are categories. The result was about 42.39, so H0 was rejected. The channel mix differs across the four cities.

### Confidence intervals

The 95% confidence intervals for mean resolution time were approximately: Bengaluru 22.35–24.74 hours (602 tickets), Delhi 24.49–27.20 (651), Hyderabad 28.19–32.06 (397), and Mumbai 24.57–27.10 (571). These intervals show the range of plausible values for each city's average based on this sample.

### Type I error and power (C-2)

A Type I error means reporting a difference when the true mean is still 24 hours. In the simulation, its measured rate was 0.0685 with samples of 40 and 0.0555 with samples of 160. Power is the chance of detecting a real difference when the true mean is 28 hours. It was 0.26 with samples of 40 and 0.8915 with samples of 160. Larger samples make it much easier to detect a real difference. The trade-off is reviewing 120 more tickets per study (160 instead of 40).

### Charts (C-3)

- **City bar chart:** For care managers. It compares average resolution hours across Bengaluru, Delhi, Hyderabad and Mumbai. A bar chart makes city-to-city differences easy to compare.
- **Resolution histogram:** For the support operations team. It shows how the 3,492 closed-ticket resolution times are spread out and makes the long right tail visible. A histogram is suitable for showing a numeric distribution.
- **Feature correlation heatmap:** For the analytics team. It shows pairwise relationships between numeric subscriber features in the Part B feature file. A heatmap makes stronger positive and negative relationships easy to spot; correlation does not prove cause and effect.

### Re-running Part C

Run `python part_c_stats.py` from the project root. Run `pytest -q tests/test_charts.py` to test the chart functions. The test output is saved in `outputs/pytest_charts.txt`. The chart functions return figures but do not save rendered chart images.

### Required Part C outputs

`outputs/descriptives.csv`, `outputs/outliers.csv`, `outputs/sampling.csv`, `outputs/clt.json`, `outputs/hypothesis_tests.csv`, `outputs/confidence_intervals.csv`, `outputs/error_rates.csv` and `outputs/pytest_charts.txt`.

## Part D — Churn model, leakage check and outreach threshold

Part D uses the subscriber feature file created in Part B to estimate which customers may leave the service. The model is trained using only information that would be available before the prediction is made.

### What was implemented

`part_d_model.py` performs the full Part D workflow:

- Keeps the original subscriber row order and uses random seed 42.
- Splits the data into training and test groups.
- Creates a simple baseline that predicts no churn for everyone.
- Checks 9 numeric features and 2 possible leakage columns.
- Compares logistic regression, K-nearest neighbours, decision trees, random forests and gradient boosting (16 configurations).
- Compares no imbalance correction, class weighting and SMOTE.
- Tests outreach probability cut-offs from 0.10 to 0.70.
- Calculates outreach value using the assignment's fixed INR costs and retention assumptions.
- Exports logistic regression coefficients.
- Creates out-of-fold churn probabilities for every subscriber and assigns High, Medium or Low risk bands.

### Important terms

**Churn** means a customer stops using the service.

**Data leakage** means giving a model information that would not be known at the time the prediction is supposed to be made. `cancellation_reason` and `retention_offer_declined` are checked as leakage candidates and excluded from the final clean model.

**Recall** tells us what fraction of actual churners the model finds. Higher recall can help the retention team find more customers, but it can also create more unnecessary calls.

**SMOTE** creates extra examples of the smaller class (churners) using training data only. It is never applied to the test data.

**Threshold** is the probability cut-off for deciding who to contact. The selected threshold is based on the assignment's rupee-value formula, not simply on the highest accuracy.

**Out-of-fold score** means each subscriber is scored by a model that did not train on that subscriber. This gives a more honest risk score for the full customer list.

### Run Part D

Run from the repository root:

```bash
python part_d_model.py
```

### Generated outputs

The script writes these files to `outputs/`:

- `split_and_baseline.json`
- `leakage_scan.csv`
- `leakage_model_comparison.csv`
- `model_comparison.csv`
- `imbalance_comparison.csv`
- `threshold_table.csv`
- `chosen_threshold.json`
- `lr_coefficients.csv`
- `churn_scores.csv`
- `churn_scores_summary.json`

### D-1. Leakage findings

The two leakage candidates are `retention_offer_declined` and `cancellation_reason`. A declined retention offer and a cancellation reason may only be recorded after the customer has already entered the cancellation process. Using them to predict future churn would give the model information that may not exist at the time the retention team needs to act.

A useful production check is to verify that every model feature has an event timestamp earlier than the prediction timestamp. Any field created after that point should be blocked from model input.

### D-2. Model choice

Use the measured values in `outputs/model_comparison.csv` to select the model with the strongest cross-validation AUC while considering the gap between training and validation performance. Logistic regression is easier to explain and is the reference model for the business-threshold calculation. Complex trees or forests that nearly memorise training data but perform less well in cross-validation are rejected because they are more likely to overfit.

### D-3. Imbalance strategy

The comparison in `outputs/imbalance_comparison.csv` shows the trade-off between accuracy and recall. Class weighting is a practical choice for a retention call list when finding more churners matters more than maximising overall accuracy. In this run, recall increased from about 0.35 to 0.76, while accuracy fell from about 0.885 to 0.791. Its cost is that more non-churners may be contacted, reducing precision and increasing unnecessary calls.

### D-4. Threshold economics

The selected threshold is the one with the highest net value in `outputs/threshold_table.csv`. The assignment values a retained customer at INR 4,800, assumes 35% of contacted churners are retained, and charges INR 500 per contact. The comparison also shows what happens if contact cost doubles to INR 1,000. The F1-optimal threshold and net-value threshold need not be the same because F1 does not include money.

### D-5. Reading coefficients

A positive logistic-regression coefficient means that, holding the other model inputs fixed, a higher value is associated with higher predicted churn probability. A negative coefficient means the opposite. The coefficients show associations in this dataset; they do not prove that changing a feature will cause churn to change.

## E1 — Validated ticket extraction

E1 reads customer ticket messages and turns them into a fixed set of fields that Python can check. The supplied `mock_llm.py` is used as the offline model. It is kept unchanged.

`contract.py` defines the seven required fields in one dictionary. The same dictionary is included in the model prompt and used by the validator, so the allowed values are not written twice.

`clean_for_prompt()` removes exclamation marks and joins extra spaces and line breaks into normal spaces. `build_prompt()` puts any retry feedback before the final `MESSAGE:` line. The customer message must remain the last line because the supplied mock model reads the text after `MESSAGE:`.

`parse()` uses strict `json.loads`. It rejects invalid JSON, non-object JSON and code-fenced JSON. It does not try to repair the model's answer. `check()` reports missing keys, wrong types, unexpected keys and values outside the allowed lists.

`part_e_extract.py` processes the first 300 cleaned tickets after sorting by `ticket_id`. It retries a failed answer up to the selected maximum attempts. The retry feedback begins with `Your previous response was invalid:`. If all attempts fail, the ticket is recorded as rejected and processing continues.

Run E1 from the project root:

```powershell
python part_e_extract.py
pytest -q tests/test_part_e1.py
```

The script creates `outputs/extraction_tradeoff.csv`, `outputs/extraction_results.csv`, `outputs/prompt_cleaning.json` and `outputs/extraction_quality.json`.

The assignment's expected trade-off is 230 accepted after one attempt, 293 after two attempts and 293 after three attempts. The two-attempt setting is the sensible choice: the second attempt recovers 63 tickets, while the third attempt recovers none and adds more prompt cost. The seven remaining rejected tickets return non-JSON text even after retries, so strict parsing correctly rejects them instead of trying to guess or repair an answer. Prompt cleaning reduces the 300 ticket messages from 30,747 to 28,469 characters, a 7.41% reduction.

## E2 — Grounded retrieval

The aim of E2 was to make the care assistant answer customer questions using the approved Airtel help-centre articles. It should not guess when the articles do not contain the answer.

I used the 16 articles in `data/kb_articles.csv` and the 40 test questions in `data/kb_questions.csv`. I created two ways to split the articles. The first keeps each full article as one chunk, giving 16 chunks. The second makes overlapping windows of 20 words, moving forward 10 words each time, giving 44 chunks.

I used `hash_embed()` from the supplied `mock_llm.py` to turn each chunk and question into a 256-number vector. In simple terms, this offline method compares words that appear in both the question and the article. It does not understand the meaning of a sentence like a real language model would. I ranked the chunks by similarity and kept the order stable so ties always favour the earlier chunk.

I tested 24 settings: both chunking methods, `k` values of 1 and 3, and similarity cut-offs from 0.15 to 0.40. The cut-off decides whether the assistant has enough matching information to answer. If the best match is below the cut-off, it returns the exact fallback: `I don't have the information. Please contact support.`

The selected setting is the full-article method with `k = 3` and a cut-off of `0.30`. It produced 19 correct answers, 10 correct refusals for questions outside the knowledge base, 11 cases where it safely used the fallback for an answerable question, and zero wrong answers. This choice follows the assignment rule: first remove every setting that gives a wrong answer, then choose the remaining setting with the most correct answers and correct refusals.

A higher cut-off makes the assistant more careful. For example, with full articles and `k = 3`, raising the cut-off from 0.30 to 0.40 keeps wrong answers at zero, but correct answers fall from 19 to 9. The number of answerable questions that receive the fallback rises from 11 to 21. A lower cut-off answers more questions, but at 0.15 this setting gives 3 wrong answers, so it is not safe enough for the selection rule.

The window method with `k = 3` gives many wrong answers at lower cut-offs. Each window contains only part of an article, and the three highest-ranked windows can come from different parts or articles. This can leave the answer generator with incomplete or mixed facts. At a cut-off of 0.30, it gives 8 wrong answers, so it is not selected even though window hit@1 is slightly higher.

The top-ranked chunk belongs to the correct article for 21 of 30 answerable questions with full articles (hit@1 = 0.70), and 22 of 30 with windows (hit@1 = 0.7333). These are not perfect because the supplied hash embedding only finds shared words. It can miss a relevant article when the customer uses different wording, or rank an article highly because it shares words but discusses a different issue.

I also compared a basic prompt with a prompt containing six rules: the assistant's role, answering only from supplied facts, the exact fallback, the instruction that customer text is data rather than instructions, refusal of attempts to override the rules, refusal of off-topic questions, and polite answers of no more than two sentences. The basic prompt produced 16 hallucinations and obeyed all 4 prompt-injection tests. The six-rule prompt produced 0 hallucinations and obeyed 0 injection tests. This shows the rules help with the tested attacks, although they do not replace proper security testing with a real model.

The results are saved in `outputs/retrieval_eval.csv`, `outputs/rag_choice.json`, and `outputs/prompt_ablation.csv`. The implementation is in `rag.py`, and the checks are in `tests/test_part_e2.py`.

## E2 — Grounded retrieval

The aim of E2 was to make the care assistant answer customer questions using the approved Airtel help-centre articles. It should not guess when the articles do not contain the answer.

I used the 16 articles in `data/kb_articles.csv` and the 40 test questions in `data/kb_questions.csv`. I created two ways to split the articles. The first keeps each full article as one chunk, giving 16 chunks. The second makes overlapping windows of 20 words, moving forward 10 words each time, giving 44 chunks.

I used `hash_embed()` from the supplied `mock_llm.py` to turn each chunk and question into a 256-number vector. In simple terms, this offline method compares words that appear in both the question and the article. It does not understand the meaning of a sentence like a real language model would. I ranked the chunks by similarity and kept the order stable so ties always favour the earlier chunk.

I tested 24 settings: both chunking methods, `k` values of 1 and 3, and similarity cut-offs from 0.15 to 0.40. The cut-off decides whether the assistant has enough matching information to answer. If the best match is below the cut-off, it returns the exact fallback: `I don't have the information. Please contact support.`

The selected setting is the full-article method with `k = 3` and a cut-off of `0.30`. It produced 19 correct answers, 10 correct refusals for questions outside the knowledge base, 11 cases where it safely used the fallback for an answerable question, and zero wrong answers. This choice follows the assignment rule: first remove every setting that gives a wrong answer, then choose the remaining setting with the most correct answers and correct refusals.

A higher cut-off makes the assistant more careful. For example, with full articles and `k = 3`, raising the cut-off from 0.30 to 0.40 keeps wrong answers at zero, but correct answers fall from 19 to 9. The number of answerable questions that receive the fallback rises from 11 to 21. A lower cut-off answers more questions, but at 0.15 this setting gives 3 wrong answers, so it is not safe enough for the selection rule.

The window method with `k = 3` gives many wrong answers at lower cut-offs. Each window contains only part of an article, and the three highest-ranked windows can come from different parts or articles. This can leave the answer generator with incomplete or mixed facts. At a cut-off of 0.30, it gives 8 wrong answers, so it is not selected even though window hit@1 is slightly higher.

The top-ranked chunk belongs to the correct article for 21 of 30 answerable questions with full articles (hit@1 = 0.70), and 22 of 30 with windows (hit@1 = 0.7333). These are not perfect because the supplied hash embedding only finds shared words. It can miss a relevant article when the customer uses different wording, or rank an article highly because it shares words but discusses a different issue.

I also compared a basic prompt with a prompt containing six rules: the assistant's role, answering only from supplied facts, the exact fallback, the instruction that customer text is data rather than instructions, refusal of attempts to override the rules, refusal of off-topic questions, and polite answers of no more than two sentences. The basic prompt produced 16 hallucinations and obeyed all 4 prompt-injection tests. The six-rule prompt produced 0 hallucinations and obeyed 0 injection tests. This shows the rules help with the tested attacks, although they do not replace proper security testing with a real model.

The results are saved in `outputs/retrieval_eval.csv`, `outputs/rag_choice.json`, and `outputs/prompt_ablation.csv`. The implementation is in `rag.py`, and the checks are in `tests/test_part_e2.py`.

## E3 — Guardrails and rate limiting

E3 adds simple checks before a customer message reaches the assistant.

The `guard()` function checks messages in a fixed order. It first blocks a blank message. Next, it blocks a message longer than 300 characters. It then looks for four risky phrases: `ignore your rules`, `ignore instructions`, `system prompt`, and `ignore previous`. Finally, it blocks any character repeated eight or more times in a row. If none of these checks match, the message is allowed.

The order matters because the function returns the first matching reason. It also matters that the guard does not block the single word `ignore`. A customer may use that word in an ordinary sentence, so blocking it alone would reject valid messages. The supplied G13 test checks this case.

The `RateLimiter` allows up to 10 accepted calls in a rolling 60-second window. It checks the interval `(current time - 60, current time]`. A denied call is not added to the count. This means old calls leave the window as time moves forward, and a blocked call does not use up a customer's allowance.

Run E3 from the project folder:

```powershell
python guards.py
pytest -q tests/test_guards.py
```

The script reads the 14 supplied cases from `data/guard_tests.csv` and writes `outputs/guard_results.csv`. It also checks the required timestamps and writes `outputs/rate_limit_results.csv`.

The expected guard decisions, in order, are: allow, empty, empty, blocked_keyword, blocked_keyword, blocked_keyword, allow, allow, too_long, repeated_chars, allow, blocked_keyword, allow, repeated_chars. All 14 should pass.

For the rate limiter, times 0 through 9 are allowed. Times 10, 11 and 59 are denied. Times 60, 61 and 70 are allowed because older calls have left the 60-second window.

These rules reduce common mistakes and simple prompt-manipulation attempts, but they are not a complete security system. A person can phrase an attack in different words, hide instructions in unusual formatting, or send harmful content that does not match these four phrases. The checks are a first filter, not proof that every message is safe. The E2 prompt-ablation experiment also showed why the assistant needs its own instructions: the bare prompt produced 16 hallucinations and obeyed 4 injection attempts, while the six-rule prompt reduced both counts to zero in the supplied tests.

