import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
from charts import chart_city_bar, chart_resolution_hist, chart_corr_heatmap

TICKETS=pd.read_csv('data/clean/tickets.csv')
FEATURE_PATH='outputs/subscriber_features.csv'
if not __import__('pathlib').Path(FEATURE_PATH).exists(): FEATURE_PATH='outputs/sql_q09_features.csv'
FEATURES=pd.read_csv(FEATURE_PATH)

def test_city_bar_title_has_digit_and_axis_contract():
    fig=chart_city_bar(TICKETS); ax=fig.axes[0]
    assert any(ch.isdigit() for ch in ax.get_title())
    assert ax.get_ylim()[0] == 0
    assert ax.get_legend() is None
    plt.close(fig)

def test_resolution_hist_title_has_digit_and_more_than_five_bars():
    fig=chart_resolution_hist(TICKETS); ax=fig.axes[0]
    assert any(ch.isdigit() for ch in ax.get_title())
    assert len(ax.patches)>5
    plt.close(fig)

def test_corr_heatmap_title_has_digit():
    fig=chart_corr_heatmap(FEATURES); ax=fig.axes[0]
    assert any(ch.isdigit() for ch in ax.get_title())
    plt.close(fig)
