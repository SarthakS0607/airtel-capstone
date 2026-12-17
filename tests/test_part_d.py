import json
from pathlib import Path
import pandas as pd

OUT=Path("outputs")
def test_part_d_outputs_exist():
    required=["split_and_baseline.json","leakage_scan.csv","leakage_model_comparison.csv",
              "model_comparison.csv","imbalance_comparison.csv","threshold_table.csv",
              "chosen_threshold.json","lr_coefficients.csv","churn_scores.csv","churn_scores_summary.json"]
    assert all((OUT/x).exists() for x in required)
def test_part_d_shapes_and_basic_targets():
    split=json.loads((OUT/"split_and_baseline.json").read_text())
    assert split["train_rows"]==1910 and split["test_rows"]==478
    assert split["train_churners"]==265 and split["test_churners"]==66
    assert len(pd.read_csv(OUT/"leakage_scan.csv"))==11
    assert len(pd.read_csv(OUT/"model_comparison.csv"))==16
    assert len(pd.read_csv(OUT/"threshold_table.csv"))==13
    assert len(pd.read_csv(OUT/"lr_coefficients.csv"))==12
    assert len(pd.read_csv(OUT/"churn_scores.csv"))==2388
