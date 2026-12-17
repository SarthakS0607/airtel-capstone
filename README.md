# Airtel Customer Care and Retention Capstone

A data cleaning, SQL, statistics, machine learning and offline care-assistant project. It helps a care team see how support is performing, spot subscribers likely to churn, and answer common questions from approved help-centre content.

All data is synthetic and was created for this assignment. None of it is real Airtel customer data.

**Status:** Parts A–E implemented. The project includes ingestion, database analysis, statistical testing, churn modelling, an offline care assistant, guardrails, a Streamlit interface and a risk-aware ticket queue.

## Contents

- [Project layout](#project-layout)
- [Setup](#setup)
- [How to run](#how-to-run)
- [Part A: Ingest, validate and clean](#part-a-ingest-validate-and-clean)
- [Part B: Database and SQL](#part-b-database-and-sql)
- [Part C: Statistical evidence](#part-c-statistical-evidence)
- [Part D: Churn model and outreach](#part-d-churn-model-and-outreach)
- [Part E: Care assistant and priority queue](#part-e-care-assistant-and-priority-queue)
- [Trade-off ledger](#trade-off-ledger)
- [Decision memo](#decision-memo)
- [Submission checklist](#submission-checklist)

## Project layout

- **Supplied tools** (must stay unchanged): `generate_data.py`, `mock_api.py`, `mock_llm.py`, `run_queries.py`
- **Part A**, ingest and clean: `part_a_ingest.py`, `schema_check.py`, `part_a_clean.py`
- **Part B**, database and SQL: `schema.sql`, `build_db.py`, `queries.sql`, `part_b_reconcile.py`
- **Part C**, statistics and charts: `part_c_stats.py`, `charts.py`
- **Part D**, churn model: `part_d_model.py`
- **Part E**, care assistant: `contract.py`, `part_e_extract.py`, `rag.py`, `guards.py`, `app.py`, `part_e_queue.py`

## Setup

Requires Python 3.12 or newer. Exact package versions are pinned in `requirements.txt`.

On Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

The supplied API and language-model files run offline, so no API key or paid service is needed. If you ever test a real key locally, keep it in `.env` and never commit it.

## How to run

Run everything from the repository root, in this order. Later parts depend on files produced by earlier ones.

```powershell
# Generate the supplied source data
python generate_data.py

# Part A: ingestion, validation, cleaning
python part_a_ingest.py
python schema_check.py
python part_a_clean.py
pytest -q tests/test_part_a.py

# Part B: database, SQL, reconciliation
python build_db.py
python run_queries.py
python part_b_reconcile.py
pytest -q tests/test_part_b.py

# Part C: statistics and chart tests
python part_c_stats.py
pytest -q tests/test_charts.py

# Part D: churn modelling
python part_d_model.py
pytest -q tests/test_part_d.py

# Part E: extraction, retrieval, guardrails and priority queue
python part_e_extract.py
python rag.py
python guards.py
python part_e_queue.py

# Run the complete test suite
pytest -q

# Start the Streamlit care console last (it occupies the terminal)
streamlit run app.py
```

All Part E scripts have been run. The extraction, retrieval, guardrail and Streamlit tests passed locally. The priority queue generated its CSV, JSON evaluation and decision memo. The complete test suite should be rerun from a clean clone before final submission.

---

## Part A: Ingest, validate and clean

Part A takes the generated subscriber data and the tickets from the mock API. The raw files are left untouched and every fix happens in the cleaning script, so the original problems stay visible in the audit report.

**A-1. Which data issues could affect churn analysis?**

Three issues stood out in the raw subscriber file.

1. **Inconsistent contract values.** There were 13 different contract strings, and 1,136 records failed the allowed-value check. Without standardising them, customers on the same contract type end up in separate groups.
2. **Incomplete or invalid tenure.** 90 values were missing and 6 more fell outside the allowed 1 to 72 month range. Tenure describes a customer's lifecycle, so these rows need handling before modelling.
3. **Unreliable monthly charges.** 60 were missing, 8 were non-positive, and the audit found 90 billing-total mismatches. These values should not be used unchecked.

Counts are in `outputs/audit_report.csv`. Raw-versus-clean results are in `outputs/validation_report.csv`.

**A-2. Which imputation method did I choose?**

I compared three ways of filling missing monthly charges on a seeded sample of 200 values:

- Plan-level median: INR 50.25 MAE
- Global median: INR 187.15 MAE
- Global mean: INR 194.38 MAE

I chose the plan-level median because plans sit at different price levels and one overall value ignores that. Against it, the global median adds INR 136.90 of error per hidden charge and the global mean adds INR 144.13.

A global value would make more sense if plan labels were missing or unreliable, or if a plan had too few records for a stable median. See `outputs/imputation_experiment.csv`.

**Results**

- Tickets fetched from the mock API: 3,594
- Unique tickets after deduplication: 3,582 (12 duplicates removed)
- API calls / data pages: 83 / 72
- HTTP 429 responses / timeouts: 9 / 1
- Simulated wait time: 19 seconds
- Raw subscriber rows: 2,450
- Exact duplicate rows / repeated keys after exact deduplication: 30 / 20
- Clean subscribers: 2,388
- Clean tickets / open tickets: 3,568 / 76
- Clean monthly usage rows: 14,328
- Raw rows with at least one validation issue: 1,255
- Clean rows with validation issues: 0
- Rejected records: 98 (12 subscribers, 14 tickets, 72 usage rows)

The cleaning script runs twice and compares SHA-256 hashes. Both subscriber-file hashes matched: `45f820bf700b1b3e275ecadc8ef9cb3a7d402b99b164ec3e9ebd74bd51a7e7a5`.

Evidence: `outputs/ingest_report.json`, `outputs/audit_report.csv`, `outputs/validation_report.csv`, `outputs/clean_log.json`, and the files under `data/clean/`.

---

## Part B: Database and SQL

The cleaned data is stored in SQLite across five related tables: `plans`, `subscribers`, `agents`, `tickets` and `monthly_usage`. Primary keys identify rows, foreign keys link related records, and unique and not-null rules keep invalid records out.

**B-1. SQLite, pandas and DuckDB; UNION and UNION ALL**

SQLite is the main database because the assignment needs a small local relational store with constraints and repeatable queries. Pandas is handy for checking results in memory, and DuckDB suits analytical queries over tabular data.

The q05 set-operation output has 1,501 rows with `UNION ALL` and 1,261 with `UNION`, a difference of 240 duplicate occurrences. Use `UNION ALL` when every occurrence matters and `UNION` when you want distinct IDs.

The q07/q08 comparison and the SQL-versus-pandas reconciliation are saved in `outputs/engine_comparison.csv` and `outputs/sql_pandas_reconciliation.csv`. Timings and agreement checks live there rather than being copied here.

**B-2. Why do the database constraints matter?**

Five negative insert tests each guard against a different problem:

- `fk_unknown_plan`: a subscriber cannot be assigned to a plan that does not exist.
- `pk_duplicate`: two subscribers cannot share an ID.
- `unique_phone`: one phone number cannot belong to several subscribers.
- `not_null_name`: a subscriber cannot be stored without a name.
- `fk_unknown_subscriber`: a ticket cannot point to a subscriber who does not exist.

A defaults test also confirms that a missing country is stored as `India` and a missing support-call count as `0`. All test inserts are rolled back, so project data is unchanged.

The database holds 8 plans, 2,388 subscribers, 30 agents, 3,568 tickets and 14,328 usage rows. Evidence: `outputs/db_counts.csv` and `outputs/constraint_tests.csv`.

---

## Part C: Statistical evidence

This part uses closed tickets only, meaning those with a recorded `resolution_hours`. That leaves 3,492 tickets.

**C-1. What do the hypothesis tests tell us?**

All tests use a 5% significance level. A p-value below 0.05 is evidence against the null hypothesis, not proof of cause.

- **T1, mean resolution time vs 24 hours.** t = 7.30, null rejected. Average resolution time differs from 24 hours.
- **T2, weekday vs weekend.** Statistic -1.34, p about 0.18, null not rejected. The sample does not give strong evidence of a difference.
- **T3, agent hours before vs after.** Paired statistic 4.82, null rejected. The paired measurements differ.
- **T4, four metro cities.** ANOVA statistic 12.38, null rejected. At least one city mean differs, though the test does not say which.
- **T5, city and support channel.** Chi-square 42.39, null rejected. Channel mix is associated with city in this dataset.

Results: `outputs/hypothesis_tests.csv`.

**C-2. Type I error, power and sample size**

A Type I error means reporting a difference when the true mean is still 24 hours. In simulation the rate was 0.0685 with 40 observations and 0.0555 with 160.

Power is the chance of detecting a real difference when the true mean is 28 hours. It rose from 0.26 at 40 observations to 0.8915 at 160. The larger sample is far more likely to catch the difference, at the cost of reviewing 120 more tickets per study. Results: `outputs/error_rates.csv`.

**C-3. Which charts are useful to each team?**

- **City bar chart** (care managers): compares average resolution hours across Bengaluru, Delhi, Hyderabad and Mumbai.
- **Resolution-time histogram** (support operations): shows the distribution of the 3,492 closed-ticket times and the long right tail.
- **Feature correlation heatmap** (analytics team): shows relationships between numeric subscriber features from the Part B feature table. Correlation does not prove cause and effect.

The chart functions return figures for inspection and testing. The assignment does not require saved or committed chart images.

**C-4. Which outlier rule should be used for manual review?**

I would start with the 1.5 IQR rule. It flags 160 tickets, a reasonable middle ground between the 254 flagged by the 1.0 rule and the 34 flagged by the 3.0 rule. The 1.0 rule adds 94 reviews over 1.5, while the 3.0 rule cuts 126 but may miss tickets that are still unusually slow. The absolute z-score rule above 3 flags 64.

These rules pick tickets to review. They do not prove that an agent or process caused a delay. Results: `outputs/outliers.csv`.

**Other findings**

- Mean resolution time 26.07 hours, median 21.9, sample SD 16.71, population SD 16.70, skew 2.06, Q1 14.9 and Q3 32.9.
- Sampling: city total-variation distance was 0.0024 for stratified, 0.0632 for simple random and 0.8276 for convenience sampling. The convenience sample also had the largest mean error, about 2.94 hours.
- Bootstrap (500 samples of 50 tickets): empirical SD of means 2.43 hours vs a theoretical standard error of 2.36, a ratio of 1.03.

Evidence: `outputs/descriptives.csv`, `outputs/outliers.csv`, `outputs/sampling.csv`, `outputs/clt.json`, `outputs/hypothesis_tests.csv`, `outputs/confidence_intervals.csv`, `outputs/error_rates.csv`, `outputs/pytest_charts.txt`.

---

## Part D: Churn model and outreach

This part uses the subscriber feature table from Part B, with `churned` as the target. The model only uses features available before a retention decision is made. Two fields that could reveal the outcome are checked for leakage and left out of the clean model.

**D-1. Which columns cause target leakage?**

The two candidates are `retention_offer_declined` and `cancellation_reason`. Either may only exist once a customer has already entered the cancellation process, so using them would hand the model information the care team would not have when it needs to act.

A production check should compare each feature's event timestamp with the prediction timestamp and exclude anything recorded after the prediction point.

Single-feature AUC was 0.923 for `retention_offer_declined` and 1.000 for `cancellation_reason`, and both were flagged. The clean model's test AUC was 0.860, against 1.000 with the leaky fields. That jump is a warning, not a reason to keep them. Evidence: `outputs/leakage_scan.csv`, `outputs/leakage_model_comparison.csv`.

**D-2. Which model did I select?**

Logistic regression had the highest mean cross-validation ROC-AUC of the 16 configurations tested, at 0.878. Gradient boosting at learning rate 0.1 was close at 0.870. The 100-tree random forest reached 0.851 with training accuracy near 1.00, a sign of overfitting. Logistic regression is also the easiest to explain to the retention team, so I used it for the threshold work. Results: `outputs/model_comparison.csv`.

**D-3. Which imbalance strategy suits a retention list?**

Class weighting, when the goal is to find more likely churners.

- No correction: recall 0.348, accuracy 0.885
- Balanced class weights: recall 0.758, accuracy 0.791
- SMOTE: recall 0.742, accuracy 0.793

The cost is precision, which falls from 0.657 to 0.373. More non-churners will land on the call list, and the care team should expect more unnecessary calls. Results: `outputs/imbalance_comparison.csv`.

**D-4. Should the threshold be chosen by F1 or business value?**

I used the assignment's net-value formula rather than F1 alone. At a threshold of 0.30 the model found 37 true positives, 33 false positives and 29 false negatives, for an estimated net value of INR 27,160.

The F1-optimal threshold was 0.25 with a net value of INR 26,700, so it does not maximise the stated business value. If the contact cost doubles from INR 500 to INR 1,000, the best tested threshold moves to 0.70 and net value drops to INR 8,880. The best call list depends on what contacting a customer actually costs. Evidence: `outputs/threshold_table.csv`, `outputs/chosen_threshold.json`.

**D-5. What do the logistic-regression coefficients mean?**

A positive coefficient means that, with other inputs held constant, a higher value of that feature goes with a higher predicted churn probability. A negative one means the reverse. Standardised coefficients make features with different units comparable.

They show association, not cause. A link between support calls and churn does not mean the calls make customers leave; other factors may explain part of it. See `outputs/lr_coefficients.csv`.

**Additional checks**

- Split: 1,910 training rows and 478 test rows.
- Out-of-fold ROC-AUC across all subscribers: 0.873.
- At the 0.30 threshold the risk bands hold 352 High, 260 Medium and 1,776 Low subscribers, with observed churn rates of 0.563, 0.192 and 0.047.

The bands separate well enough to prioritise review, but they are not guarantees for any individual customer. Evidence: `outputs/split_and_baseline.json`, `outputs/churn_scores_summary.json`.

---

## Part E: Care assistant and priority queue

*Status: E1 to E4 are implemented. The care console is tested locally and the queue results are recorded below.*

Part E uses the supplied offline model stand-in. It extracts ticket fields, retrieves answers from the approved knowledge base, and stops unsupported or unsafe requests from being treated as normal questions.

**E-1. How many extraction attempts should be allowed?**

Each model response is checked against a fixed Python contract using strict JSON parsing and validation of required keys, types and allowed values. When a response fails, the next prompt includes feedback saying why.

The implementation notes show 230 accepted tickets after one attempt and 293 after two. A third attempt adds nothing. I would allow two: the retry recovers 63 more tickets, and a third only adds prompt cost. Seven tickets stay rejected because the mock model returns non-JSON prose for them, and repairing that output would be guesswork.

Prompt cleaning cut the first 300 ticket messages from 30,747 to 28,469 characters, a 7.41% reduction.

The current run generated `outputs/extraction_tradeoff.csv`, `outputs/extraction_results.csv`, `outputs/prompt_cleaning.json` and `outputs/extraction_quality.json`. The issue-type agreement was 1.00.

**E-2. Which retrieval configuration did I choose?**

I tested full-article chunks and overlapping 20-word windows, with `k` of 1 and 3 and thresholds from 0.15 to 0.40. The chosen setup is **full articles, k = 3, threshold 0.30**, which gave 19 correct answers, 10 correct refusals and no wrong answers on the supplied evaluation set.

Raising the threshold makes the assistant more cautious but also sends more answerable questions to the fallback. From 0.30 to 0.40 on full articles with `k = 3`, wrong answers stayed at zero but correct answers dropped from 19 to 9. Lowering it to 0.15 produced 3 wrong answers.

Windows had a slightly higher hit@1 (0.7333 vs 0.70), but the window configuration still produced 8 wrong answers at 0.30. The supplied hash embeddings compare shared words, not meaning, so a high similarity score can still point to an incomplete or unrelated passage.

The six-rule prompt cut hallucinations from 16 to 0 and obeyed prompt-injection attempts from 4 to 0 in the supplied tests. That does not prove a real model would resist every attack.

Evidence: `outputs/retrieval_eval.csv`, `outputs/rag_choice.json`, `outputs/prompt_ablation.csv`.

**E-3. What do the guardrails prevent?**

The guard checks messages in this order: blank input, more than 300 characters, a small set of instruction-override phrases, and a character repeated eight or more times. A message containing only the word `ignore` is allowed, since the word shows up in ordinary customer questions.

The rate limiter allows up to 10 accepted calls in a rolling 60-second window, and denied calls are not counted. This limits repeated requests but is not a full security system. The keyword list can miss differently worded attacks, and a rate limit says nothing about whether a question is safe to answer. The guard and the retrieval prompt work together, but both need testing beyond the supplied cases.

`python guards.py` writes `outputs/guard_results.csv` and `outputs/rate_limit_results.csv`.

**Care console.** The Streamlit app in `app.py` is the care-console interface. It uses the same retrieval and guard functions, displays the answer or fallback/refusal, and keeps question history in Streamlit session state. The history is session-based; it is not a permanent database and may reset when a new session starts. The app tests passed (5 tests). Start it with `streamlit run app.py` after running the data-generation and evaluation scripts.

**E-4. Does risk-aware ticket ordering improve the care team's queue?**

I compared two 25-ticket queues. The urgency-only queue sorts by urgency and then ticket age. The risk-aware queue keeps urgency as the first rule and uses churn risk to rank tickets within that urgency level.

- Overall subscriber base churn rate: **13.86%**.
- Urgency-only queue: 25 distinct subscribers, 3 churners, and a **12.00%** churn rate.
- Risk-aware queue: 23 distinct subscribers, 14 churners, and a **60.87%** churn rate.
- Risk-aware queue churn rate was **4.39 times** the overall base churn rate.
- The urgency-only queue still contained 17 Low-risk tickets.
- All 25 tickets in the risk-aware queue were urgent. Its first ticket was T0003 for subscriber S0995, a High-risk technical issue with predicted churn probability 0.7427.

This suggests risk-aware ordering concentrates retention attention on a higher-risk group. It does not mean urgency should be ignored: urgency remains the first sorting rule. The risk-aware queue also contains repeated subscribers, so it has 23 distinct subscribers across 25 tickets. Evidence: `outputs/queue_evaluation.json`, `outputs/priority_queue.csv` and `outputs/queue_decision_memo.txt`.

---

## Trade-off ledger

Each entry lists what I compared, the evidence, what I picked and what the pick costs. B-1 timings are in the committed comparison files.

**A-2: Imputation**
- Compared: global mean, global median, plan median
- Evidence: MAE of INR 194.38, 187.15 and 50.25 (`outputs/imputation_experiment.csv`)
- Chose: plan median
- Cost: needs enough valid records in each plan for a stable median.

**B-1: Engine and set operation**
- Compared: SQLite, pandas, DuckDB; `UNION` vs `UNION ALL`
- Evidence: 1,261 rows with `UNION`, 1,501 with `UNION ALL`; engine comparison and reconciliation are recorded in `outputs/engine_comparison.csv` and `outputs/sql_pandas_reconciliation.csv`.
- Chose: SQLite for the constrained local database; pandas and DuckDB were used for comparison and analytical work.
- Cost: SQLite is convenient and portable, but is not intended for concurrent, large-scale production workloads.

**C-2: Sample size**
- Compared: 40 vs 160 observations
- Evidence: power 0.26 vs 0.8915; Type I error 0.0685 vs 0.0555 (`outputs/error_rates.csv`)
- Chose: 160 when detecting a real difference matters
- Cost: 120 more ticket reviews per study.

**C-4: Outlier rule**
- Compared: IQR multipliers 1.0, 1.5, 3.0; z-score above 3
- Evidence: 254, 160, 34 and 64 outliers (`outputs/outliers.csv`)
- Chose: IQR 1.5
- Cost: sends more cases to review than the strictest rule and still needs human judgement.

**D-2: Model**
- Compared: logistic regression, KNN, trees, random forests, gradient boosting
- Evidence: mean CV AUC of 0.878 (logistic), 0.870 (gradient boosting), 0.851 (random forest, 100 trees) (`outputs/model_comparison.csv`)
- Chose: logistic regression
- Cost: may miss nonlinear patterns that a more complex model could capture.

**D-3: Imbalance**
- Compared: no correction, class weights, SMOTE
- Evidence: recall 0.348, 0.758, 0.742; accuracy 0.885, 0.791, 0.793 (`outputs/imbalance_comparison.csv`)
- Chose: balanced class weights
- Cost: lower precision, so more non-churners get calls.

**D-4: Threshold**
- Compared: F1-optimal 0.25 vs net-value 0.30
- Evidence: net value INR 26,700 vs 27,160; doubled contact cost selects 0.70 (`outputs/chosen_threshold.json`)
- Chose: 0.30 at the stated INR 500 contact cost
- Cost: depends on the cost and retention assumptions staying realistic.

**E-1: Extraction attempts**
- Compared: one, two or three attempts
- Evidence: 230, 293 and 293 accepted tickets after one, two and three attempts (`outputs/extraction_tradeoff.csv`).
- Chose: two attempts
- Cost: seven tickets stay rejected; a third attempt adds prompt cost without recovering more tickets.

**E-2: Retrieval**
- Compared: full articles vs windows; several `k` values and thresholds
- Evidence: full articles, k = 3, 0.30 gave 19 correct, 0 wrong, 10 correct refusals (`outputs/retrieval_eval.csv`)
- Chose: full articles, k = 3, threshold 0.30
- Cost: some answerable questions still get the fallback, and hash embeddings depend on word overlap.

**E-4: Queue ordering**
- Compared: urgency-only vs risk-aware 25-ticket queues.
- Evidence: urgency-only churn rate 12.00%; risk-aware churn rate 60.87%; risk-aware rate was 4.39 times the overall 13.86% base rate. The urgency-only queue included 17 Low-risk tickets (`outputs/queue_evaluation.json`).
- Chose: keep urgency first, then use churn risk to rank tickets within the same urgency level.
- Cost: risk ranking can reduce waiting-time fairness and the risk-aware queue contains 23 distinct subscribers across 25 tickets.

---

## Decision memo

I recommend a care-team workflow that keeps ticket urgency as the first priority, uses churn risk to rank tickets within the same urgency level, and answers questions only when approved help-centre content supports them. The churn model achieved an out-of-fold AUC of 0.873. The High-risk group had a 56.3% observed churn rate compared with 4.7% in the Low-risk group. At a 0.30 outreach threshold, estimated net value was INR 27,160 under the assignment's assumptions. The risk-aware queue had a 60.87% churn rate versus 12.00% for the urgency-only queue, or 4.39 times the overall base rate. Retrieval selected full-article chunks with k = 3 and a 0.30 threshold, with zero wrong answers in the supplied evaluation. The six-rule prompt reduced tested hallucinations and injection compliance from 16 and 4 to zero.

The three main risks are: the data is synthetic and may not represent real customers; model scores and financial value depend on assumptions and need monitoring; and keyword guardrails plus hash-based retrieval cannot detect every unsafe or misleading request. I would pilot the workflow with human review, monitor outcomes and fairness, and keep urgency ahead of churn risk.

---

## Submission checklist

- [ ] All required scripts, SQL files, tests and output files are committed.
- [ ] The four supplied Python files are unchanged.
- [ ] `requirements.txt` pins the exact versions used.
- [ ] `.gitignore` contains `.env`, `data/care.db` and `__pycache__/`.
- [ ] `pytest.ini` is the required committed two-line file.
- [ ] Every command in **How to run** succeeds on a clean clone, in order.
- [ ] `outputs/engine_comparison.csv` and `outputs/sql_pandas_reconciliation.csv` are present and checked.
- [x] E1 extraction reports and E3 guard/rate-limit reports generated locally. Confirm they are committed on `main`.
- [x] `app.py` and `tests/test_app.py` are present and the app tests passed locally.
- [x] `part_e_queue.py`, `outputs/priority_queue.csv`, `outputs/queue_evaluation.json` and `outputs/queue_decision_memo.txt` were generated.
- [x] The E-4 answer, ledger entry and decision memo use the measured queue results.
- [x] No PDFs, screenshots, charts, hosted dashboards, external app links or second-repository links are committed.
- [x] The public repository's default branch is `main`, and the submitted URL points to `main`.