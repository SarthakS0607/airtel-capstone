"""Matplotlib chart functions for Part C. Functions return figures; they do not save images."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

METRO=['Bengaluru','Delhi','Hyderabad','Mumbai']

def _closed(tickets):
    d=tickets.copy(); d['resolution_hours']=pd.to_numeric(d['resolution_hours'],errors='coerce')
    return d[d.resolution_hours.notna()].copy()

def chart_city_bar(tickets):
    d=_closed(tickets); means=d[d.city.isin(METRO)].groupby('city').resolution_hours.mean().reindex(METRO)
    fig,ax=plt.subplots(figsize=(8,5)); means.plot(kind='bar',ax=ax,color='#3478A8')
    ax.set_title(f'Mean resolution time by metro city (overall {d.resolution_hours.mean():.1f} hours)')
    ax.set_xlabel('City'); ax.set_ylabel('Mean resolution hours'); ax.set_ylim(bottom=0); ax.get_legend() and ax.get_legend().remove(); fig.tight_layout(); return fig

def chart_resolution_hist(tickets):
    d=_closed(tickets); fig,ax=plt.subplots(figsize=(8,5))
    ax.hist(d.resolution_hours,bins=20,edgecolor='white')
    ax.set_title(f'Distribution of {len(d)} closed-ticket resolution times')
    ax.set_xlabel('Resolution hours'); ax.set_ylabel('Number of tickets'); fig.tight_layout(); return fig

def chart_corr_heatmap(features):
    d=features.copy(); numeric=d.select_dtypes(include='number')
    corr=numeric.corr(numeric_only=True)
    fig,ax=plt.subplots(figsize=(10,8)); im=ax.imshow(corr,cmap='coolwarm',vmin=-1,vmax=1,aspect='auto')
    ax.set_xticks(range(len(corr.columns))); ax.set_xticklabels(corr.columns,rotation=90,fontsize=7)
    ax.set_yticks(range(len(corr.columns))); ax.set_yticklabels(corr.columns,fontsize=7)
    ax.set_title(f'Feature correlation heatmap ({len(numeric)} subscribers)')
    fig.colorbar(im,ax=ax,label='Correlation'); fig.tight_layout(); return fig
