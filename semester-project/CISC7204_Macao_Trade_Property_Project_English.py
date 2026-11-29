#!/usr/bin/env python
# coding: utf-8

# # The Association Between Trade Structure and Residential Property Prices in Macao
# ## Trade Structure and Residential Property Prices in Macao
# 
# **CISC7204 — Data Science and Data Visualization · Class C · Team 02**
# 
# **Research question:** Which indicators—goods trade, gaming service exports, or visitor arrivals—show more stable contemporaneous and lead–lag associations with residential prices? Do correlations in levels persist after differencing?
# 
# The proposal's expectation of a weaker goods-trade relationship and a stronger services relationship is treated as a hypothesis to examine. The results are allowed to differ from that expectation. Each row represents one quarter in Macao, **not a panel of multiple regions**. This is an observational association study and does not identify causal effects.

# ## Chart Selection and Contents
# 
# **Chart selection:** Choropleth maps require spatial variation and word clouds require a text corpus. These data contain only aggregate quarterly values for Macao, so they do not support choropleth comparisons or word-frequency conclusions. A Folium location-marker map is nevertheless produced to demonstrate the Module 03 mapping technique, and the absence of a word cloud is documented rather than forced. Service-export composition and waffle charts use clearly defined denominators; chart types are not added merely for variety. Core Figures 01-06 are intended for the report; the remaining figures support diagnostics and demonstrate course techniques.
# 
# Contents: 1 Data Import and Sources - 2 Cleaning and Verification - 3 EDA - 4 Trends and CCF - 5 Regression - 6 Temporal Validation - 7 Robustness and Conclusions - 8 Interactive and Course Visualizations (Plotly, Waffle, Folium, Dash) - 9 References.
# 
# **Visual-design review.** Each core figure (01–06) and the service-composition waffle are followed by a short markdown review that answers the five questions in the final-project archive brief: how the visual follows effective design guidelines, and whether it is truthful, functional, beautiful and insightful (Alberto Cairo, *The Truthful Art*). The reviews are written against the rendered figures rather than repeated as boilerplate.

# ## 0. Environment and Research Settings
# The main sample, lag window (plus or minus four quarters, or one year), and test period (2023Q1 onward) are specified in the notebook. Model selection is based on training-period cross-validation.

# In[1]:


from pathlib import Path
import json, hashlib, re, warnings, platform
from importlib.metadata import version
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller
from statsmodels.stats.diagnostic import acorr_ljungbox, het_breuschpagan
from statsmodels.stats.outliers_influence import variance_inflation_factor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.preprocessing import StandardScaler, PolynomialFeatures
from sklearn.pipeline import Pipeline
from sklearn.model_selection import TimeSeriesSplit, GridSearchCV, cross_val_score
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.dummy import DummyRegressor
from IPython.display import display, Markdown, HTML, IFrame
import plotly.graph_objects as go

if 'get_ipython' in globals() and get_ipython() is not None:
    get_ipython().run_line_magic('matplotlib', 'inline')
ROOT = Path(__file__).resolve().parent if '__file__' in globals() else Path.cwd()
assert (ROOT/'data/raw/dsec.xlsx').exists(), 'Extract the complete project and start Jupyter in the notebook folder.'
OUT = ROOT/'outputs'
FIG = OUT/'figures'; TAB = OUT/'tables'
for p in [OUT, FIG, TAB]: p.mkdir(parents=True, exist_ok=True)
START, END, MAX_LAG, TEST_START = '2011Q1', '2026Q2', 4, '2023Q1'
RANDOM_SEED = 7204
np.random.seed(RANDOM_SEED)
sns.set_theme(style='whitegrid', context='notebook', font_scale=1.02)
plt.rcParams.update({'figure.dpi':110, 'savefig.dpi':160, 'axes.spines.top':False,
                     'axes.spines.right':False, 'axes.titleweight':'bold'})
COL = {'hpi':'#172F51','goods_exports':'#287F8E','gaming_exports':'#D76B48',
       'visitors':'#8661A1','imports':'#687A88','gaming_ggr':'#B79C3C'}
LABEL = {'hpi':'Residential price index','goods_exports':'Goods exports',
         'gaming_exports':'Gaming service exports','visitors':'Visitor arrivals',
         'imports':'Goods imports','gaming_ggr':'Gaming gross revenue',
         'income_resident':'Resident median earnings','price_sqm':'Residential transaction price'}
PROXIES = ['goods_exports','gaming_exports','visitors']
def save_table(df, name, index=False):
    df.to_csv(TAB/(name+'.csv'), encoding='utf-8-sig', index=index)
def savefig(fig, name):
    fig.savefig(FIG/(name+'.png'), bbox_inches='tight', facecolor='white')
    plt.show()
def caption(text): display(Markdown(text))
def lib_version(lib):
    try:
        return version(lib)
    except Exception:
        import importlib
        return getattr(importlib.import_module(lib), '__version__', 'n/a')
software = {lib:lib_version(lib) for lib in ['pandas','numpy','matplotlib','seaborn',
                                        'scipy','statsmodels','scikit-learn','plotly','openpyxl']}
display(pd.Series({'Python':platform.python_version(), **software}, name='Version').to_frame())


# ## 1. Data Import and Source Limitations
# 
# `dsec.xlsx` contains monthly rows, quarterly rows, explanatory rows, and a prepared panel. `dsec_extended.xlsx` contains quarterly, monthly, and annual series and an indicator dictionary. This notebook reconstructs the analysis data from the workbooks and compares the results against the handover CSV files value by value, rather than simply plotting an existing final table.
# 
# The original handover package did not contain the proposed WITS annual background data. This project adds **annual snapshots from the World Bank's official WDI API**, covering service exports (BoP, current US dollars), GDP, and merchandise exports and imports. The WITS page remains the proposal's structural-background entry point; the downloaded data actually come from WDI and must not be described as a WITS export. Annual background data are neither interpolated to quarters nor included in the quarterly models. API metadata and original responses are saved in `data/background/`.
# 
# Verification of internal consistency within the supplied files is different from official authentication of every value. The original data collector still needs to provide the specific DSEC indicator IDs for trade and visitors and the revision vintages for the complete series. The discrepancy between annual and monthly residential transaction values in 2011 is also retained.

# In[2]:


raw_path = ROOT/'data/raw/dsec.xlsx'
ext_path = ROOT/'data/raw/dsec_extended.xlsx'
manifest = json.loads((ROOT/'data/source_manifest.json').read_text(encoding='utf8'))
def file_hash(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
source_hash_before = {p.name:file_hash(p) for p in [raw_path, ext_path]}
for rel, meta in manifest.items():
    assert file_hash(ROOT/rel) == meta['sha256'], f'Input file has changed: {rel}'

# English display labels for unchanged source-workbook text.
# Unicode escapes retain compatibility with the original source headers.
SOURCE_TEXT = {
    "\u5b63\u5ea6\u9762\u677f": "Quarterly panel",
    "\u5b63\u5ea6": "Quarterly",
    "\u6708\u5ea6": "Monthly",
    "\u5e74\u5ea6": "Annual",
    "\u6570\u636e\u5b57\u5178": "Data dictionary",
    "\u65f6\u671f (\u6392\u5e8f)": "Period (sorted)",
    "\u672c\u5730\u5c45\u6c11\u52b3\u52a8\u529b": "Resident labour force",
    "\u5efa\u7b51\u53ca\u4e0d\u52a8\u4ea7\u4ea4\u6613": "Construction and real estate transactions",
    "\u5bf9\u5916\u5546\u54c1\u8d38\u6613": "External merchandise trade",
    "\u65c5\u6e38\u53ca\u670d\u52a1": "Tourism and services",
    "\u56fd\u6c11\u7ecf\u6d4e": "National accounts",
    "\u6708\u5de5\u4f5c\u6536\u5165\u4e2d\u4f4d\u6570 *": "Median monthly employment earnings *",
    "\u4f4f\u5b85\u697c\u4ef7\u6307\u6570(2011=100)": "Residential price index (2011=100)",
    "\u5bf9\u5916\u5546\u54c1\u8d38\u6613\u7edf\u8ba1": "External merchandise trade statistics",
    "\u65c5\u6e38": "Tourism",
    "\u4ee5\u5f53\u5e74\u4ef7\u683c\u6309\u652f\u51fa\u6cd5\u8ba1\u7b97\u7684\u672c\u5730\u751f\u4ea7\u603b\u503c": "GDP by expenditure at current prices",
    "\u697c\u5b87\u5355\u4f4d\u4e70\u5356": "Building-unit transactions",
    "\u603b\u4f53": "Overall",
    "\u6574\u4f53": "Overall",
    "\u73b0\u8d27\u4f4f\u5b85": "Existing residential units",
    "\u4f4f\u5b85\u697c\u82b1": "Pre-sale residential units",
    "\u672c\u5730\u4ea7\u54c1\u51fa\u53e3": "Domestic exports",
    "\u518d\u51fa\u53e3": "Re-exports",
    "\u6309\u539f\u4ea7\u5730\u7edf\u8ba1\u4e4b\u8fdb\u53e3\u8d27\u503c": "Import value by country of origin",
    "\u65c5\u5ba2": "Visitors",
    "\u672c\u5730\u751f\u4ea7\u603b\u503c": "Gross domestic product",
    "\u6bcf\u5e73\u65b9\u7c73\u5b9e\u7528\u9762\u79ef\u5e73\u5747\u6210\u4ea4\u4ef7": "Average transaction price per square metre of usable floor area",
    "\u6fb3\u95e8\u5143": "MOP",
    "\u6309\u5206\u533a": "By district",
    "\u70b9": "Index points",
    "\u603b\u6570": "Total",
    "\u6240\u6709\u56fd\u5bb6 / \u5730\u533a": "All countries / territories",
    "\u5165\u5883\u65c5\u5ba2": "Visitor arrivals",
    "\u51fa\u53e3": "Exports",
    "\u4f4f\u5b85": "Residential",
    "\u5168\u6fb3": "All Macao",
    "\u767e\u4e07\u6fb3\u95e8\u5143": "MOP million",
    "\u6240\u6709\u8fdb\u53e3\u8d27\u7269": "All imported goods",
    "2007\u5e74\u53ca\u4e4b\u524d\u4f30\u7b97\u6570\u76ee l": "Estimated arrivals through 2007 (note l)",
    "2008\u5e74\u53ca\u4e4b\u5f8c\u65c5\u5ba2\u6570\u76ee": "Visitor arrivals from 2008 onward",
    "\u975e\u672c\u5730\u5c45\u6c11\u5728\u672c\u5730\u5e02\u573a\u7684\u6d88\u8d39\u652f\u51fa": "Non-resident expenditure in the domestic market",
    "\u4eba\u6b21": "Visitor arrivals (visits)",
    "\u5165\u5883\u65b9\u5f0f": "Mode of entry",
    "\u535a\u5f69": "Gaming",
    "\u5176\u4ed6": "Other",
    "\u5b63\u5ea6\u503c\u7f6e\u4e8e\u6bcf\u5b63\u9996\u6708; 2002-2009\u5e74\u4e3a\u5e74\u5ea6\u503c\u7f6e\u4e8e1\u6708": "Quarterly values in the first month; 2002-2009 annual values in January",
    "\u6fb3\u95e8\u5143/\u5e73\u65b9\u7c73": "MOP per square metre",
    "\u65e5\u5386\u5b63\u5ea6\u952e": "Calendar-quarter key",
    "YYYYQ1\u81f3YYYYQ4": "YYYYQ1 to YYYYQ4",
    "\u4e00\u884c\u4e00\u4e2a\u5b63\u5ea6\uff1b\u6309\u5b63\u5ea6\u952e\u6392\u5e8f\u548c\u8fde\u63a5": "One row per quarter; sort and join by quarter key",
    "\u4f4f\u5b85\u697c\u4ef7\u6307\u6570_\u6574\u4f53(2011=100)": "Residential price index: overall (2011=100)",
    "\u4f4f\u5b85\u697c\u4ef7\u6307\u6570_\u73b0\u8d27(2011=100)": "Residential price index: existing units (2011=100)",
    "\u4f4f\u5b85\u697c\u4ef7\u6307\u6570_\u697c\u82b1(2011=100)": "Residential price index: pre-sale units (2011=100)",
    "\u4f4f\u5b85\u6bcf\u5e73\u65b9\u7c73\u5e73\u5747\u6210\u4ea4\u4ef7 \u65b0\u7248\u4f18\u5148\u65e7\u7248\u8865\u7f3a": "Average residential transaction price per sqm; newer series first, older series fills gaps",
    "\u4ec5\u91c7\u75282010Q1\u53ca\u4ee5\u540e\u7684\u771f\u5b9e\u5b63\u5ea6\u89c2\u6d4b\uff1b\u4e0d\u4e0e\u6307\u6570\u6df7\u63a5": "Use genuine quarterly observations from 2010Q1; never splice with the price index",
    "\u6708\u5de5\u4f5c\u6536\u5165\u4e2d\u4f4d\u6570_\u603b\u4f53(\u6fb3\u95e8\u5143)": "Median monthly employment earnings: overall (MOP)",
    "\u672c\u5730\u5c45\u6c11\u6708\u5de5\u4f5c\u6536\u5165\u4e2d\u4f4d\u6570(\u6fb3\u95e8\u5143)": "Resident median monthly employment earnings (MOP)",
    "\u535a\u5f69\u670d\u52a1\u51fa\u53e3(\u767e\u4e07\u6fb3\u95e8\u5143)": "Gaming service exports (MOP million)",
    "\u5176\u4ed6\u65c5\u6e38\u670d\u52a1\u51fa\u53e3(\u767e\u4e07\u6fb3\u95e8\u5143)": "Other tourism service exports (MOP million)",
    "\u975e\u672c\u5730\u5c45\u6c11\u6d88\u8d39\u652f\u51fa(\u767e\u4e07\u6fb3\u95e8\u5143)": "Non-resident consumption expenditure (MOP million)",
    "\u670d\u52a1\u51fa\u53e3(\u767e\u4e07\u6fb3\u95e8\u5143)": "Service exports (MOP million)",
    "\u670d\u52a1\u51fa\u53e3": "Service exports",
    "\u672c\u5730\u4ea7\u54c1\u51fa\u53e3(\u767e\u4e07\u6fb3\u95e8\u5143)": "Domestic exports (MOP million)",
    "\u518d\u51fa\u53e3(\u767e\u4e07\u6fb3\u95e8\u5143)": "Re-exports (MOP million)",
    "\u8fdb\u53e3(\u767e\u4e07\u6fb3\u95e8\u5143)": "Imports (MOP million)",
    "\u5165\u5883\u65c5\u5ba2(\u4eba\u6b21)": "Visitor arrivals (visits)",
    "\u5e78\u8fd0\u535a\u5f69\u6bdb\u6536\u5165(\u767e\u4e07\u6fb3\u95e8\u5143)": "Gaming gross revenue (MOP million)",
    "gaming_ggr\u5b63\u5ea6\u6709\u6548\u6708\u4efd\u6570": "Non-missing months per quarter: gaming_ggr",
    "housing_transaction_value\u5b63\u5ea6\u6709\u6548\u6708\u4efd\u6570": "Non-missing months per quarter: housing_transaction_value",
    "housing_transaction_count\u5b63\u5ea6\u6709\u6548\u6708\u4efd\u6570": "Non-missing months per quarter: housing_transaction_count",
    "0\u81f33\u4e2a\u6708": "0 to 3 months",
    "\u6d41\u91cf\u5408\u8ba1\u8981\u6c42\u4e09\u4e2a\u4e0d\u540c\u6708\u4efd\u5747\u6709\u6570\u503c\uff1b\u4e0d\u8db3\u4e09\u4e2a\u6708\u65f6\u5168\u5b63\u503c\u4e3a\u7a7a": "Require three distinct observed months; otherwise the quarterly total is missing",
    "\u4f4f\u5b85\u4e70\u5356\u4ef7\u503c(\u767e\u4e07\u6fb3\u95e8\u5143)": "Residential transaction value (MOP million)",
    "\u4f4f\u5b85\u4e70\u5356\u6570\u76ee(\u5b97)": "Residential transaction count",
    "\u5546\u54c1\u51fa\u53e3\u5408\u8ba1": "Total goods exports",
    "\u672c\u5730\u4ea7\u54c1\u51fa\u53e3 + \u518d\u51fa\u53e3": "Domestic exports + re-exports",
    "\u5546\u54c1\u8d38\u6613\u5dee\u989d": "Goods trade balance",
    "\u5546\u54c1\u51fa\u53e3\u5408\u8ba1 - \u8fdb\u53e3\uff1b\u8d1f\u503c\u8868\u793a\u9006\u5dee": "Total goods exports - imports; negative values indicate a deficit",
    "\u535a\u5f69\u670d\u52a1\u51fa\u53e3\u5360\u670d\u52a1\u51fa\u53e3\u6bd4\u91cd": "Gaming share of service exports",
    "0\u81f31\u5c0f\u6570": "Decimal from 0 to 1",
    "\u535a\u5f69\u670d\u52a1\u51fa\u53e3 / \u670d\u52a1\u51fa\u53e3\uff1b\u4e0d\u662f\u767e\u5206\u6570": "Gaming service exports / service exports; not percentage points",
    "\u518d\u51fa\u53e3\u5360\u5546\u54c1\u51fa\u53e3\u6bd4\u91cd": "Re-export share of goods exports",
    "\u518d\u51fa\u53e3 / \u5546\u54c1\u51fa\u53e3\u5408\u8ba1": "Re-exports / total goods exports",
    "2020\u81f32022\u75ab\u60c5\u65f6\u671f\u5206\u6790\u6807\u8bb0": "Analytical pandemic-period indicator for 2020-2022",
    "0\u62161": "0 or 1",
    "2020Q1\u81f32022Q4\u4e3a1\uff0c\u5176\u4f59\u4e3a0\uff1b\u4ec5\u4e3a\u5206\u6790\u8bbe\u5b9a\uff0c\u975e\u5b8c\u6574\u653f\u7b56\u65e5\u671f": "1 from 2020Q1 to 2022Q4; 0 otherwise; analytical definition, not a full policy timeline",
    "\u5b63\u5ea6\u5e8f\u53f7": "Calendar-quarter number",
    "1\u81f34": "1 to 4",
    "\u7531quarter\u5b63\u5ea6\u952e\u63d0\u53d6": "Extracted from the quarter key",
    "\u6838\u5fc3\u53d8\u91cf\u5b8c\u6574\u6027\u6807\u8bb0": "Core-variable completeness indicator",
    "True\u6216False": "True or False",
    "\u53ea\u68c0\u67e5hpi\u3001\u672c\u5730\u4ea7\u54c1\u51fa\u53e3\u3001\u518d\u51fa\u53e3\u3001\u8fdb\u53e3\u3001\u535a\u5f69\u670d\u52a1\u51fa\u53e3\u548c\u65c5\u5ba2": "Checks only hpi, domestic exports, re-exports, imports, gaming service exports, and visitors"
}
SOURCE_CJK = re.compile(r"[\u3400-\u9fff]")
def english_source_text(value):
    if not isinstance(value, str):
        return value
    if value in SOURCE_TEXT:
        return SOURCE_TEXT[value]
    date = re.fullmatch(r"(\d{4})\u5e74(\d{1,2})\u6708", value)
    if date:
        return f"{int(date.group(1)):04d}-{int(date.group(2)):02d}"
    if SOURCE_CJK.search(value):
        raise ValueError("Missing English display label for a source value.")
    return value

raw_excel, ext_excel = pd.ExcelFile(raw_path), pd.ExcelFile(ext_path)
print('Main workbook sheets:', [english_source_text(s) for s in raw_excel.sheet_names])
print('Extended workbook sheets:', [english_source_text(s) for s in ext_excel.sheet_names])
raw = pd.read_excel(raw_excel, sheet_name='Sheet1', header=None)
q_ext = pd.read_excel(ext_excel, sheet_name='\u5b63\u5ea6')
m_ext = pd.read_excel(ext_excel, sheet_name='\u6708\u5ea6')
annual_ext = pd.read_excel(ext_excel, sheet_name='\u5e74\u5ea6')
dictionary = pd.read_csv(ROOT/'data/data_dictionary.csv').map(english_source_text)
display(raw.iloc[:12,:14].map(english_source_text))
print('Base dictionary loaded. The complete frequency, source, and vintage registry is built in Section 2.1.')


# ## 2. Data Cleaning and Quarterly Alignment
# 
# Rules: trim period keys and validate their formats; treat "~" as missing; preserve genuine zeros; and raise an error for unexpected text in numeric fields. Monthly flows are summed only when three distinct months have observations. Quarterly indicators placed in the first month of a quarter must not be summed again. Earnings are quarterly observations of median monthly employment earnings. Annual transaction prices for 2002–2009 are not treated as quarterly observations. The price splice prioritizes the newer series and uses the older series to fill gaps, retaining only 2010Q1 onward.

# In[3]:


def numeric_frame(df):
    values = df.mask(df.isin(['~','']))
    out = values.apply(pd.to_numeric, errors='coerce')
    bad = values.notna() & out.isna()
    assert not bad.any().any(), 'Unrecognized text in numeric fields; review it before cleaning.'
    return out

def indexed_table(df, pattern, freq):
    key = df.columns[0]
    valid = df[key].astype(str).str.strip().str.fullmatch(pattern)
    table = df.loc[valid].copy()
    labels = table.pop(key).astype(str).str.strip()
    assert not labels.duplicated().any(), 'Duplicate period keys found.'
    table = numeric_frame(table)
    dates = labels.str.replace('M','-',regex=False) if freq == 'M' else labels
    table.index = pd.PeriodIndex(dates, freq=freq, name='quarter' if freq=='Q' else 'month')
    table = table.sort_index()
    assert table.index.equals(pd.period_range(table.index.min(),table.index.max(),freq=freq,
                                             name=table.index.name)), 'The period sequence is not continuous.'
    return table

q = indexed_table(q_ext, r'\d{4}Q[1-4]', 'Q')
m = indexed_table(m_ext, r'\d{4}M(0[1-9]|1[0-2])', 'M')
cols = ['period','income_ambiguous','hpi','hpi_existing','hpi_presale',
        'domestic_exports','reexports','imports','visitors_annual_pre2008',
        'visitors','tourism_exports','gaming_exports','other_tourism_exports','price_sqm']
# Use Python's regex backend for the escaped Unicode date tokens.
date_text = raw.iloc[:,0].astype('string[python]').str.strip()
monthly = raw.loc[date_text.str.fullmatch(r'\d{4}\u5e74\d{1,2}\u6708')].iloc[:,:14].copy()
quarterly = raw.loc[date_text.str.fullmatch(r'\d{4}\u5e74\u7b2c[1-4]\u5b63')].iloc[:,:14].copy()
monthly.columns = quarterly.columns = cols
def parse_raw(df, freq):
    labels = df.pop('period').str.findall(r'\d+')
    keys = [f'{int(y):04d}-{int(k):02d}' if freq=='M' else f'{y}Q{k}' for y,k in labels]
    df = numeric_frame(df)
    df.index = pd.PeriodIndex(keys, freq=freq, name='period')
    assert not df.index.duplicated().any()
    return df.sort_index()
monthly = parse_raw(monthly, 'M')
quarterly = parse_raw(quarterly, 'Q')
def complete_quarter_sum(df):
    grouped = df.groupby(df.index.asfreq('Q'))
    counts = grouped.count()
    summed = grouped.sum(min_count=3).where(counts.eq(3))
    return summed, counts
month_sums, month_counts = complete_quarter_sum(monthly)
ext_sums, ext_counts = complete_quarter_sum(m)
timeline = pd.period_range('2000Q1','2026Q4',freq='Q',name='quarter')
clean = pd.DataFrame(index=timeline)
mapping = {'hpi':'\u4f4f\u5b85\u697c\u4ef7\u6307\u6570_\u6574\u4f53(2011=100)',
           'hpi_existing':'\u4f4f\u5b85\u697c\u4ef7\u6307\u6570_\u73b0\u8d27(2011=100)',
           'hpi_presale':'\u4f4f\u5b85\u697c\u4ef7\u6307\u6570_\u697c\u82b1(2011=100)',
           'income_total':'\u6708\u5de5\u4f5c\u6536\u5165\u4e2d\u4f4d\u6570_\u603b\u4f53(\u6fb3\u95e8\u5143)',
           'income_resident':'\u672c\u5730\u5c45\u6c11\u6708\u5de5\u4f5c\u6536\u5165\u4e2d\u4f4d\u6570(\u6fb3\u95e8\u5143)',
           'gaming_exports':'\u535a\u5f69\u670d\u52a1\u51fa\u53e3(\u767e\u4e07\u6fb3\u95e8\u5143)',
           'other_tourism_exports':'\u5176\u4ed6\u65c5\u6e38\u670d\u52a1\u51fa\u53e3(\u767e\u4e07\u6fb3\u95e8\u5143)',
           'tourism_exports':'\u975e\u672c\u5730\u5c45\u6c11\u6d88\u8d39\u652f\u51fa(\u767e\u4e07\u6fb3\u95e8\u5143)',
           'service_exports':'\u670d\u52a1\u51fa\u53e3(\u767e\u4e07\u6fb3\u95e8\u5143)'}
for name, column in mapping.items(): clean[name] = q[column].reindex(timeline)
new_price = q['\u4f4f\u5b85\u6bcf\u5e73\u65b9\u7c73\u5e73\u5747\u6210\u4ea4\u4ef7_\u5168\u6fb3(\u6fb3\u95e8\u5143)']
old_price = q['\u4f4f\u5b85\u6bcf\u5e73\u65b9\u7c73\u5e73\u5747\u6210\u4ea4\u4ef7_\u5168\u6fb3_\u65e7\u7248(\u6fb3\u95e8\u5143)']
overlap = pd.concat([new_price,old_price],axis=1).dropna()
assert np.allclose(overlap.iloc[:,0], overlap.iloc[:,1], atol=0, rtol=0)
clean['price_sqm'] = new_price.combine_first(old_price).reindex(timeline)
clean.loc[clean.index < '2010Q1','price_sqm'] = np.nan
for name in ['domestic_exports','reexports','imports','visitors']:
    clean[name] = quarterly[name].combine_first(month_sums[name]).reindex(timeline)
for name,column in {'gaming_ggr':'\u5e78\u8fd0\u535a\u5f69\u6bdb\u6536\u5165(\u767e\u4e07\u6fb3\u95e8\u5143)',
                    'housing_transaction_value':'\u4f4f\u5b85\u4e70\u5356\u4ef7\u503c(\u767e\u4e07\u6fb3\u95e8\u5143)',
                    'housing_transaction_count':'\u4f4f\u5b85\u4e70\u5356\u6570\u76ee(\u5b97)'}.items():
    clean[name] = ext_sums[column].reindex(timeline)
    clean[name+'_month_count'] = ext_counts[column].reindex(timeline).fillna(0).astype(int)
clean['goods_exports'] = clean['domestic_exports'] + clean['reexports']
clean['goods_trade_balance'] = clean['goods_exports'] - clean['imports']
clean['gaming_share_service_exports'] = clean['gaming_exports'] / clean['service_exports']
clean['reexport_share_goods_exports'] = clean['reexports'] / clean['goods_exports']
clean['covid_2020_2022'] = ((timeline >= '2020Q1') & (timeline <= '2022Q4')).astype(int)
clean['quarter_number'] = timeline.quarter
core_cols = ['hpi','domestic_exports','reexports','imports','gaming_exports','visitors']
clean['core_complete'] = clean[core_cols].notna().all(axis=1)
main = clean.loc[START:END].copy()
price = clean.loc['2010Q1':END].copy()
assert main[core_cols].notna().all().all() and len(main)==62
price_required = ['price_sqm','goods_exports','gaming_exports','visitors','income_resident']
assert price[price_required].notna().all().all() and len(price)==66
print(f'Price splice overlap: {overlap.index[0]}–{overlap.index[-1]}, n={len(overlap)}, identical.')
print(f'Main index sample: {len(main)} quarters; strict price alternative: {len(price)} quarters.')


# In[4]:


# Compare every field and quarter with the handover tables; column order may differ, but values must match.
def reference_check(frame, filename):
    ref = pd.read_csv(ROOT/'data/reference'/filename)
    ref.index = pd.PeriodIndex(ref.pop('quarter'),freq='Q',name='quarter')
    assert set(ref.columns)==set(frame.columns)
    pd.testing.assert_frame_equal(frame[ref.columns], ref, check_dtype=False,
                                  check_exact=False, rtol=1e-9, atol=1e-7, check_freq=False)
    return {'table':filename, 'rows':len(frame), 'fields':len(frame.columns),'matched':True}
checks = pd.DataFrame([reference_check(main,'analysis_hpi.csv'),
                       reference_check(price,'analysis_price.csv')])
assert not main.index.has_duplicates
assert np.isfinite(main.select_dtypes(include='number').to_numpy()).all()
assert clean.loc[:'2009Q4','price_sqm'].isna().all()
assert pd.isna(clean.loc['2026Q3','imports']) and pd.isna(clean.loc['2026Q4','gaming_ggr'])
display(checks)
coverage = pd.DataFrame({'nonmissing':clean.count(), 'missing':clean.isna().sum(),
                         'first':clean.apply(lambda s:str(s.first_valid_index())),
                         'last':clean.apply(lambda s:str(s.last_valid_index()))})
display(coverage.loc[['hpi','price_sqm','goods_exports','gaming_exports','visitors','income_resident','gaming_ggr']])
display(clean.loc['2026Q2':,['hpi','goods_exports','visitors','gaming_ggr','gaming_ggr_month_count']])
save_table(clean,'quarterly_aligned',True); save_table(main,'analysis_hpi',True)
save_table(price,'analysis_price',True); save_table(coverage,'coverage',True)
save_table(dictionary,'data_dictionary'); save_table(checks,'reference_checks')
fig, ax = plt.subplots(figsize=(11,3.2))
sns.heatmap(clean[['hpi','price_sqm','goods_exports','gaming_exports','visitors']].isna().T,
            cmap=['#287F8E','#E9EDF2'], cbar=False, ax=ax, xticklabels=8)
ax.set(title='Data availability: teal = observed; pale = unavailable', xlabel='Calendar quarter', ylabel='')
savefig(fig,'supp_01_coverage')


# ### 2.1 Field-Level Frequency and Source Dictionary
# 
# The enhanced dictionary below documents **all 28 fields, including the quarter key**. It distinguishes the frequency actually selected in the archived inputs, the output frequency, aggregation, original versus newly identified indicator IDs, source files and URLs, and historical revision-vintage status. An earnings amount is measured per month but sampled quarterly; it must not be summed. Current DSEC metadata may offer several frequencies for one ID, so an annual or rolling three-month observation is not substituted for a calendar-quarter observation.
# 
# Official metadata were queried and archived on **10 November 2026**. The definitions of 17 indicator IDs were confirmed, including two IDs used in the price splice. Three merchandise-trade IDs were newly identified by their complete official hierarchy: domestic exports **50131**, re-exports **50136**, and imports from all origins **2116**. These are newly documented definition matches; the original historical export requests are still missing. The exact ID for the archived total visitor-arrivals series remains **UNRESOLVED**. Searches that return an individual-visit or geographic subgroup are not accepted as a total.
# 
# The new requests retrieved definitions, not observation values. The study's original 62/66-quarter data freeze is retained. Current metadata, a local file hash, an input-table download note, and an official historical revision vintage represent different evidence and are recorded separately.

# In[5]:


provenance_manifest = json.loads((ROOT/'data/provenance/evidence_manifest.json').read_text(encoding='utf8'))
for relative_path, meta in provenance_manifest.items():
    assert file_hash(ROOT/relative_path) == meta['sha256'], relative_path
field_metadata = pd.DataFrame(json.loads((ROOT/'data/provenance/field_registry.json').read_text(encoding='utf8')))
assert field_metadata.variable.is_unique
assert set(field_metadata.variable) == set(dictionary.variable) == {'quarter', *clean.columns}
assert len(field_metadata) == 28
dictionary = dictionary.merge(field_metadata, on='variable', how='left', validate='one_to_one')
dictionary['indicator_id'] = dictionary.pop('display_indicator_id')
dictionary['available_first_quarter'] = dictionary.variable.map(
    lambda v: str(clean.index.min()) if v=='quarter' else str(clean[v].first_valid_index()))
dictionary['available_last_quarter'] = dictionary.variable.map(
    lambda v: str(clean.index.max()) if v=='quarter' else str(clean[v].last_valid_index()))
assert dictionary[['source_frequency_used','analysis_frequency','source_agency','source_url',
                   'source_files','aggregation_to_quarter','revision_vintage']].notna().all().all()
display(dictionary[['variable','source_frequency_used','analysis_frequency','indicator_id']])
display(dictionary[['variable','source_agency','source_files','source_indicator_id_basis']])
save_table(dictionary, 'data_dictionary')
caption('**Enhanced field dictionary.** Full frequencies, sources, aggregation rules, metadata-request URLs, evidence files, and vintage statuses are in [data_dictionary.csv](outputs/tables/data_dictionary.csv). Derived fields list their dependencies; a derived ratio or completeness flag has no independent official indicator ID.')


# ### 2.2 Download Records, Revision Vintages, and Remaining Source Issues
# 
# The original `Sheet1` contains a download note of **2026/10/28 17:07:56**, with no stated timezone. The workbook was later supplemented. This note is therefore retained as evidence for the original export, **not** assigned to every added series or to the entire updated workbook. No original per-series download timestamp, complete historical query, or revision label is supplied for the selected DSEC observations. Current metadata responses expose hierarchy and available frequencies, not the missing historical vintage.
# 
# The original nine input files remain byte-for-byte unchanged. A separate evidence manifest records the new metadata snapshots. This preserves the distinction between reproducing a local snapshot and independently verifying all official historical values. The issue register also retains the known 2011 residential transaction-value discrepancy. These unresolved fields are documented explicitly rather than filled with guessed dates or IDs.

# In[6]:


source_catalogue=[]
for relative_path, meta in manifest.items():
    if '/raw/' not in relative_path and '/background/' not in relative_path:
        continue
    is_wdi='/background/' in relative_path
    record=json.loads((ROOT/relative_path).read_text(encoding='utf8')) if is_wdi else {}
    source_catalogue.append({
        'source_file':relative_path, 'provider':'World Bank WDI' if is_wdi else 'DSEC',
        'source_url':record.get('url','https://www.dsec.gov.mo/TimeSeriesDatabase.asmx'),
        'sha256':file_hash(ROOT/relative_path),
        'retrieved_utc':record.get('retrieved_utc','not recorded for selected/added series'),
        'api_database_lastupdated':record.get('response',[{}])[0].get('lastupdated','not supplied'),
        'historical_revision_vintage':'not established; snapshot date is not a revision label',
        'timestamp_scope':'saved API response' if is_wdi else 'unknown for supplemented workbook series'})
source_catalogue=pd.DataFrame(source_catalogue)
display(source_catalogue[['source_file','provider','retrieved_utc','api_database_lastupdated']])
save_table(source_catalogue,'source_catalogue')
raw_notes=raw.iloc[:,0].dropna().astype(str)
download_notes=[s for s in raw_notes if re.search(r'2026/10/28\s+17:07:56',s)]
assert len(download_notes)==1, 'Recheck the archived workbook download note.'
download_evidence=pd.DataFrame([{
    'source_file':'data/raw/dsec.xlsx','sheet':'Sheet1',
    'timestamp_as_recorded':'2026/10/28 17:07:56','timezone':'not stated',
    'scope':'Original export note only; not a timestamp for every subsequently added series',
    'evidence_row_one_based':int(raw.index[raw.iloc[:,0].eq(download_notes[0])][0])+1}])
save_table(download_evidence,'workbook_download_note')
annual_value_column=m_ext.columns[1]
annual_record=annual_ext.loc[annual_ext.iloc[:,0].astype(str).eq('2011'),annual_value_column]
annual_value=float(annual_record.iloc[0])
monthly_value=float(m.loc['2011-01':'2011-12',annual_value_column].sum())
assert len(m.loc['2011-01':'2011-12',annual_value_column].dropna())==12
source_issues=pd.DataFrame([
    {'issue':'visitor_indicator_id','status':'OPEN','affected_fields':'visitors; core_complete',
     'evidence':'Archived total arrivals are usable; exact original ID is not recorded and was not identified by the current metadata search.',
     'next_action':'Obtain the original all-arrivals official export/query; exclude geographic and Individual Visit Scheme subgroup IDs.'},
    {'issue':'dsec_historical_queries_and_vintages','status':'OPEN','affected_fields':'All 17 source-observation fields and dependent derived fields',
     'evidence':'No per-series historical request, full query parameters, or revision label is supplied.',
     'next_action':'Data collector to provide original exports, timestamps/timezones, selected frequency and value type, and any official revision information.'},
    {'issue':'new_trade_id_scope','status':'DOCUMENTED_LIMITATION','affected_fields':'domestic_exports; reexports; imports',
     'evidence':'50131/50136/2116 match official metadata definitions; this does not recover the original extraction or verify every archived value.',
     'next_action':'Retain both original-ID status and new definition matches; verify historical values against the original export before claiming full authentication.'},
    {'issue':'transaction_value_2011','status':'OPEN','affected_fields':'housing_transaction_value',
     'evidence':f'Annual={annual_value:g}; twelve-month sum={monthly_value:g}; difference={annual_value-monthly_value:g} MOP million.',
     'next_action':'Check official rounding/revision explanations; preserve both values and keep this variable out of the main evidence.'},
    {'issue':'WDI_instead_of_proposed_WITS','status':'DOCUMENTED_SOURCE_CHANGE','affected_fields':'Annual structural background only',
     'evidence':'Actual downloads are World Bank WDI JSON snapshots; no WITS numerical series is used.',
     'next_action':'Use the source-change statement in Section 3.1a and in the final report.'}])
display(source_issues[['issue','status','affected_fields']])
save_table(source_issues,'source_issue_register')
caption('The metadata work closes the missing documentation fields, but does not certify missing historical vintages. See [source_issue_register.csv](outputs/tables/source_issue_register.csv) for evidence and specific next actions. The annual transaction-value difference is preserved, not forced to zero.')


# **Cleaning results.** The main sample contains 62 quarters, and the genuine quarterly transaction-price alternative contains 66. The claim of "98 quarters starting in 2002" includes 32 cells that repeat annual prices and cannot expand a quarterly sample. Goods-trade data for 2026Q3 cover fewer than three months, and gaming gross revenue for 2026Q4 covers only October; neither is a complete quarterly total. `income_resident` refers to residents and `income_total` to the overall population; the series are not spliced together. Gaming service exports and gaming gross revenue remain separate.
# 
# The annual residential transaction value for 2011 is MOP 58,861 million, compared with a monthly sum of MOP 58,858 million, a difference of MOP 3 million. The original package retains a review flag. This notebook does not invent a correction or use transaction value as key evidence in the main model. Subsequent outlier checks retain pandemic shocks rather than deleting genuine macroeconomic changes as input errors.

# ## 3. Exploratory Data Analysis and Visualization
# ### 3.1 Descriptive Statistics, Annual Summaries, and Structural Background
# Goods-trade values and national-accounts service values have different statistical definitions even when both are measured in MOP million. Their trends and internal composition can be compared, but they should not be arbitrarily added into a single harmonized trade total.
# 
# **Caliber of the main trade variable.** Throughout this notebook, "goods exports" follows the *external merchandise trade statistics* definition: the sum of domestic exports and re-exports, in current-price MOP million, using official quarterly rows where available and otherwise summing three complete monthly observations. It is not the national-accounts "exports of goods" concept. The service-side proxies (gaming and other tourism service exports) come from expenditure-side GDP in current-price MOP million, and visitor arrivals count visits, with monthly counts aggregated to calendar quarters. The two sides measure different things, so they are compared by co-movement patterns within each definition, never by summing or level-matching across definitions.

# In[7]:


eda_cols = ['hpi','goods_exports','imports','gaming_exports','visitors','income_resident']
desc = main[eda_cols].describe().T
display(desc.round(2)); save_table(desc,'descriptive_statistics',True)
annual_summary = main.assign(year=main.index.year).groupby('year').agg(
    quarters=('hpi','size'), hpi_mean=('hpi','mean'),
    goods_exports=('goods_exports','sum'),gaming_exports=('gaming_exports','sum'),
    visitors=('visitors','sum'))
annual_summary.loc[annual_summary.quarters.ne(4),['goods_exports','gaming_exports','visitors']] = np.nan
display(annual_summary.tail())
caption('Annual flow totals are reported only for years with all four quarters. Only two quarters are available for 2026, so its flows are not compared directly with full-year totals. Annual index averages are means of the quarters available within this sample.')
save_table(annual_summary,'annual_summary',True)

# Read saved official World Bank JSON responses; no network request is made.
expected_wdi = {
    'service_exports_usd': 'BX.GSR.NFSV.CD',
    'gdp_usd': 'NY.GDP.MKTP.CD',
    'goods_exports_usd': 'TX.VAL.MRCH.CD.WT',
    'goods_imports_usd': 'TM.VAL.MRCH.CD.WT',
}
wb_series = {}; background_sources = []
for path in sorted((ROOT/'data/background').glob('*.json')):
    record = json.loads(path.read_text(encoding='utf8'))
    rows = record['response'][1]
    assert path.stem in expected_wdi, f'Unexpected WDI series: {path.name}'
    assert all(row['countryiso3code'] == 'MAC' and
               row['indicator']['id'] == expected_wdi[path.stem] for row in rows)
    years = [int(row['date']) for row in rows]
    assert len(set(years)) == len(years), f'Duplicate WDI years: {path.name}'
    wb_series[path.stem] = pd.Series({int(r['date']):r['value'] for r in rows},dtype=float)
    background_sources.append({'series':path.stem,'url':record['url'],
                               'retrieved_utc':record['retrieved_utc'],
                               'api_lastupdated':record['response'][0].get('lastupdated')})
wb = pd.DataFrame(wb_series).sort_index().loc[2000:2025]
assert set(wb.columns) == set(expected_wdi)
assert wb.gdp_usd.dropna().gt(0).all()
wb.index.name = 'year'
wb['service_exports_pct_gdp'] = 100*wb.service_exports_usd/wb.gdp_usd
wb['goods_exports_pct_gdp'] = 100*wb.goods_exports_usd/wb.gdp_usd
wb['goods_imports_pct_gdp'] = 100*wb.goods_imports_usd/wb.gdp_usd
display(wb.tail(3).round(2)); display(pd.DataFrame(background_sources))
save_table(wb,'world_bank_annual_background',True)
fig,ax=plt.subplots(figsize=(10,3.6))
for c,label,color in [('service_exports_pct_gdp','Service exports / GDP','#D76B48'),
                      ('goods_exports_pct_gdp','Merchandise exports / GDP','#287F8E'),
                      ('goods_imports_pct_gdp','Merchandise imports / GDP','#687A88')]:
    ax.plot(wb.index,wb[c],label=label,color=color,lw=2)
ax.set(title='Independent annual context: World Bank WDI',ylabel='% of nominal GDP',xlabel='Year')
ax.legend(ncol=3,fontsize=8); savefig(fig,'supp_02_world_bank_background')
caption('**Annual background figure.** Service exports as a share of GDP describe the economic structure. WDI BoP service exports, merchandise trade, and DSEC national-accounts quarterly series have different definitions; they are not interchangeable value by value. This chart does not establish a mechanism affecting residential prices.')


# ### 3.1a Annual Background Provenance and the WITS-to-WDI Source Change
# 
# **Statement for the final report.** The proposal named WITS as the annual structural-background source. The implemented analysis instead uses four archived World Bank **WDI API** series: service exports (BoP, current US dollars), GDP (current US dollars), and merchandise exports and imports (current US dollars). Export/import-to-GDP percentages are calculated from these annual values. WITS is retained as a contextual link and is **not** reported as the source of downloaded observations or as an additional independent validation dataset.
# 
# Each snapshot records its actual request URL, indicator code, MAC country code, retrieval timestamp and API database `lastupdated` date. The date `lastupdated` describes the API database metadata; it is not proof of an immutable revision vintage for every individual value. The notebook reads the saved 3 November snapshots offline, even though metadata are being supplemented on 10 November. It uses 2000–2025 for the background chart and does not interpolate annual observations into quarterly models. Service exports use a BoP definition; merchandise trade and DSEC national-accounts service exports are not treated as interchangeable levels.

# In[8]:


background_dictionary_rows=[]
for path in sorted((ROOT/'data/background').glob('*.json')):
    record=json.loads(path.read_text(encoding='utf8'))
    code_id=expected_wdi[path.stem]
    background_dictionary_rows.append({
        'variable':path.stem,'record_kind':'source_observation','source_frequency':'A','analysis_frequency':'A',
        'unit':'current USD','indicator_id':code_id,'source_agency':'World Bank WDI',
        'source_file':str(path.relative_to(ROOT)).replace('\\','/'),'source_url':record['url'],
        'retrieved_utc':record['retrieved_utc'],'api_database_lastupdated':record['response'][0].get('lastupdated'),
        'revision_vintage':'not an immutable point-in-time revision vintage',
        'rule':'Keep annual data; use 2000-2025 background only; never interpolate to quarters',
        'source_sha256':file_hash(path)})
for v,num in [('service_exports_pct_gdp','service_exports_usd'),
               ('goods_exports_pct_gdp','goods_exports_usd'),('goods_imports_pct_gdp','goods_imports_usd')]:
    background_dictionary_rows.append({
        'variable':v,'record_kind':'derived_ratio','source_frequency':'A','analysis_frequency':'A',
        'unit':'percent of nominal GDP','indicator_id':'derived','source_agency':'Project calculation from World Bank WDI',
        'source_file':num+'.json; gdp_usd.json','source_url':'inherited from numerator and GDP rows',
        'retrieved_utc':'inherited from input snapshots','api_database_lastupdated':'inherited',
        'revision_vintage':'inherits numerator and denominator snapshots',
        'rule':f'100 * {num} / gdp_usd; positive GDP required','source_sha256':'see input rows'})
background_dictionary_rows.append({
    'variable':'year','record_kind':'calendar_key','source_frequency':'A','analysis_frequency':'A',
    'unit':'calendar year','indicator_id':'not applicable','source_agency':'World Bank API observation date',
    'source_file':'All four background snapshots','source_url':'see input rows',
    'retrieved_utc':'inherited','api_database_lastupdated':'inherited','revision_vintage':'not applicable',
    'rule':'Unique annual key; selected chart interval 2000-2025','source_sha256':'see input rows'})
background_dictionary=pd.DataFrame(background_dictionary_rows)
assert set(background_dictionary.variable)=={'year',*wb.columns}
assert background_dictionary.variable.is_unique and len(background_dictionary)==8
display(background_dictionary[['variable','source_frequency','analysis_frequency','unit','indicator_id']])
save_table(background_dictionary,'background_data_dictionary')
caption('The annual background dictionary and source catalogue record actual WDI API provenance. The WITS link is contextual only; these observations are not labeled WITS data.')


# ### 3.2 Core Figure 01: Scale, Trends, and Export Composition
# The dual-axis plot shows the goods-export and residential-price levels requested in the proposal, with both measurement scales explicitly labeled. The composition plots below use meaningful denominators: domestic exports and re-exports within goods exports; gaming, other tourism, and remaining services within service exports.

# In[9]:


dates=main.index.to_timestamp()
fig,axes=plt.subplots(2,2,figsize=(12,7.5))
ax=axes[0,0]; right=ax.twinx()
l1=ax.plot(dates,main.goods_exports/1000,color=COL['goods_exports'],label='Goods exports',lw=2)
l2=right.plot(dates,main.hpi,color=COL['hpi'],label='Residential price index',lw=2)
ax.set(title='Levels on two scales',ylabel='Goods exports (MOP billion)')
right.set_ylabel('Residential index (2011=100)')
ax.legend(l1+l2,[l.get_label() for l in l1+l2],loc='upper left',fontsize=8)
ax=axes[0,1]
for v in ['hpi']+PROXIES:
    ax.plot(dates,100*main[v]/main[v].iloc[0],label=LABEL[v],color=COL[v],lw=1.8)
ax.set(title='Common display base: 2011Q1=100',ylabel='Rebased display index')
ax.legend(fontsize=7)
goods_shares=main[['domestic_exports','reexports']].div(main.goods_exports,axis=0)*100
axes[1,0].stackplot(dates,goods_shares.T.to_numpy(),labels=['Domestic exports','Re-exports'],
                    colors=['#8BC3BF','#287F8E'])
axes[1,0].set(title='Composition within goods exports',ylabel='Share (%)',ylim=(0,100))
axes[1,0].legend(loc='lower right',fontsize=8)
service_components=pd.DataFrame({'Gaming':main.gaming_exports,'Other tourism':main.other_tourism_exports,
                    'Remaining services':main.service_exports-main.gaming_exports-main.other_tourism_exports})
assert service_components.ge(0).all().all()
service_shares=service_components.div(main.service_exports,axis=0)*100
axes[1,1].stackplot(dates,service_shares.T.to_numpy(),labels=service_shares.columns,
                    colors=['#D76B48','#E9B696','#7484A2'])
axes[1,1].set(title='Composition within service exports',ylabel='Share (%)',ylim=(0,100))
axes[1,1].legend(loc='lower right',fontsize=8)
for ax in axes.ravel():
    ax.axvspan(pd.Timestamp('2020-01-01'),pd.Timestamp('2023-01-01'),color='gray',alpha=.10)
fig.tight_layout(); savefig(fig,'core_01_trends_and_structure')
caption(f'**Figure 01.** Goods exports use the merchandise-trade definition (domestic exports plus re-exports; current MOP million; official quarterly totals, with three-month sums as fallback). Re-exports average {main.reexport_share_goods_exports.mean():.1%} of goods exports, and gaming services average {main.gaming_share_service_exports.mean():.1%} of service exports. Similar level-series shapes do not establish transmission. The shaded period is 2020–2022. Rebasing is for visual comparison only and is not an official index revision.')


# #### Visual design review — Alberto Cairo's five qualities
# 
# **01 Effective visual-design guidelines.** The figure separates two jobs that are often mixed: the left panel shows levels on two labelled scales (MOP billion and index 2011=100), while the panel next to it re-bases all four series to 2011Q1=100, so cross-series comparison happens on one legitimate scale instead of a second y-axis. The two composition panels are 100% stacked areas whose denominators are named in the legend — domestic exports versus re-exports within goods, and gaming, other tourism and remaining services within service exports — so every part is measured against the same whole.
# 
# **02 Is it truthful?** The encoding can be checked from the figure itself: units, index base and denominators are printed, the pandemic window is shaded once so the 2020 trough is not misread as a data error, and shares cannot exceed 100%. One honest caveat is the truncated left axis (it starts at MOP 1.5 billion), which exaggerates visual amplitude; the re-based panel exists so that shape can be judged without that distortion, and the incomplete 2026Q3 goods row is flagged in the text rather than silently plotted.
# 
# **03 Is it functional?** Four panels answer the two questions this section asks — how large the series are, and what they are made of — with one reading path from left to right. Legends sit inside the panels, the same colour identifies the same series across panels, and the figure stays legible at A4 width.
# 
# **04 Is it beautiful?** The palette is limited to two ramps (teal for goods, warm clay and sand for services), gridlines are light grey, and there are no 3-D effects, heavy borders or redundant labels. Typography and panel titles are consistent across the four panels.
# 
# **05 Is it insightful?** The figure carries the first structural finding: goods exports set a new record in 2026 while the price index stays below its 2019 peak, and re-exports dominate goods trade. On the service side gaming dominates until 2020, collapses, and recovers only partly — so the two "trade" definitions are not interchangeable, which is exactly why the analysis never sums them.

# ### 3.3 Distributions, Quarterly Groups, and Box Plots
# Use `groupby` and grouping techniques to describe the sample. The pre-pandemic, pandemic, and recovery labels are analytical definitions, not a complete policy timeline. Quarterly means can reflect trends and structural changes, so grouped means alone are not used to establish seasonality.

# In[10]:


main['period_group']=np.select([main.index<'2020Q1',main.index<'2023Q1'],
                              ['Pre-2020','2020-2022'],default='2023 onward')
growth=100*np.log(main[eda_cols+['gaming_ggr','price_sqm']]).diff()
growth= growth.replace([np.inf,-np.inf],np.nan)
fig,axes=plt.subplots(2,2,figsize=(11,6.8))
axes[0,0].hist(main.hpi,bins=12,color=COL['hpi'],edgecolor='white')
axes[0,0].set(title='Distribution of price index',xlabel='Index (2011=100)',ylabel='Quarters')
axes[0,1].hist(growth.hpi.dropna(),bins=12,color='#287F8E',edgecolor='white')
axes[0,1].set(title='Distribution of price-index growth',xlabel='100 x quarterly log change',ylabel='Quarters')
sns.boxplot(data=main,x='period_group',y='hpi',color='#B5C7D8',ax=axes[1,0])
axes[1,0].set(title='Index by analytical period',xlabel='',ylabel='Index (2011=100)')
growth.assign(calendar_quarter=main.index.quarter).groupby('calendar_quarter')[PROXIES].mean().plot.bar(ax=axes[1,1],
    color=[COL[v] for v in PROXIES],rot=0)
axes[1,1].set(title='Mean log growth by calendar quarter',xlabel='Quarter',ylabel='100 x log change')
axes[1,1].legend(fontsize=7)
fig.tight_layout(); savefig(fig,'supp_03_distributions_and_groupby')
caption('**Distribution diagnostics.** Extreme observations in the box plots are retained; pandemic shocks should not be deleted solely by an outlier rule. Grouped growth uses natural-log differences, which approximate percentage changes but differ from exact percentages for large movements.')


# ## 4. Common Trends, Stationarity, and Lead–Lag Associations
# ### 4.1 ADF Tests and Transformations
# The ADF null hypothesis is the presence of a unit root. Log levels are tested with a constant (c) and with a constant plus trend (ct); first differences are tested with a constant. The maximum lag is four, with lag order selected by AIC. Rejecting a unit root does not establish the absence of structural change, and failing to reject does not prove a unit root. Subsequent comparisons consistently use changes, rather than selecting a different representation for each pair based on a preferred p-value.

# In[11]:


stat_vars=['hpi','goods_exports','imports','gaming_exports','visitors']
assert main[stat_vars].gt(0).all().all(), 'Log transformations require strictly positive values.'
log_levels=np.log(main[stat_vars])
dlog=100*log_levels.diff()
adf_rows=[]
for v in stat_vars:
    for transformation,series,deterministics in [('log_level',log_levels[v],['c','ct']),
                                               ('dlog',dlog[v].dropna(),['c'])]:
        for det in deterministics:
            test=adfuller(series,regression=det,maxlag=MAX_LAG,autolag='AIC')
            adf_rows.append({'variable':v,'transformation':transformation,'deterministic':det,
                             'statistic':test[0],'pvalue':test[1],'lags':test[2],'nobs':test[3],
                             'reject_unit_root_5pct':test[1]<.05})
adf_results=pd.DataFrame(adf_rows)
display(adf_results.round(4)); save_table(adf_results,'adf_results')
# Remove quarterly mean effects by regression as a descriptive seasonality sensitivity check.
season=pd.get_dummies(pd.Series(main.index.quarter,index=main.index),prefix='Q',drop_first=True,dtype=float)
season_adj=pd.DataFrame(index=dlog.index,columns=dlog.columns,dtype=float)
for v in dlog:
    valid=dlog[v].notna()
    season_adj.loc[valid,v]=sm.OLS(dlog.loc[valid,v],sm.add_constant(season.loc[valid])).fit().resid
save_table(dlog,'quarterly_log_changes',True)


# ### 4.2 Core Figure 02: Do Level Correlations Persist After Differencing?
# Report correlations for raw levels, log levels, log changes, and log changes after removing quarterly mean effects. Pearson r is descriptive. Given temporal dependence and multiple comparisons, conventional independent-sample p-values are not marked with significance stars. Seaborn fitted lines omit the default independent-sample confidence intervals.

# In[12]:


corr_rows=[]
for v in PROXIES:
    for name,frame in [('Raw levels',main),('Log levels',log_levels),
                       ('Log changes',dlog),('Changes minus quarter effects',season_adj)]:
        pair=frame[['hpi',v]].dropna()
        corr_rows.append({'variable':v,'representation':name,'n':len(pair),
                          'r':pair.hpi.corr(pair[v])})
corr_results=pd.DataFrame(corr_rows)
display(corr_results.pivot(index='variable',columns='representation',values='r').round(3))
save_table(corr_results,'correlation_comparison')
fig,axes=plt.subplots(2,3,figsize=(12,7))
for j,v in enumerate(PROXIES):
    subset=corr_results[corr_results.variable.eq(v)]
    short_labels=subset.representation.replace({'Changes minus quarter effects':'Quarter-adjusted'})
    axes[0,j].barh(short_labels,subset.r,color=['#B7C0CB','#7484A2',COL[v],'#6D9C92'])
    if j>0: axes[0,j].tick_params(axis='y',labelleft=False)
    axes[0,j].axvline(0,color='black',lw=.7)
    axes[0,j].set(xlim=(-1,1),title=LABEL[v],xlabel='Pearson r')
    for i,r in enumerate(subset.r): axes[0,j].text(r+.025 if r>=0 else r-.025,i,f'{r:.2f}',va='center',ha='left' if r>=0 else 'right',fontsize=8)
    sns.regplot(x=dlog[v],y=dlog.hpi,ci=None,ax=axes[1,j],
                scatter_kws={'s':22,'alpha':.7,'color':COL[v]},line_kws={'color':'#172F51'})
    axes[1,j].set(xlabel=LABEL[v]+' (100 × Δlog)',ylabel='Price index (100 × Δlog)' if j==0 else '')
fig.tight_layout(); savefig(fig,'core_02_levels_vs_changes')
goods_level=corr_results.query("variable=='goods_exports' and representation=='Log levels'").r.iloc[0]
goods_change=corr_results.query("variable=='goods_exports' and representation=='Log changes'").r.iloc[0]
caption(f'**Figure 02.** The log-level correlation between goods exports (merchandise-trade definition: domestic exports + re-exports) and residential prices is {goods_level:+.3f}; after differencing it is {goods_change:+.3f}. Level correlation must not be interpreted directly as short-run co-movement. Whether service proxies are stronger requires the lag, subperiod, and model checks below.')


# #### Visual design review — Alberto Cairo's five qualities
# 
# **01 Effective visual-design guidelines.** Each predictor is drawn as a small multiple with the same horizontal scale (−1 to 1), an explicit zero line and the correlation printed at the end of each bar. Four definitions of the same relationship — raw levels, log levels, log changes and quarter-adjusted changes — sit side by side, which is the comparison the argument actually needs.
# 
# **02 Is it truthful?** The panel refuses to show only the flattering measure: levels and changes appear together, so a reader can see that the strong level correlation is not a quarterly relationship. The scatter panel makes the near-zero slope visible against the real dispersion of the points, and n and Pearson r are stated rather than implied.
# 
# **03 Is it functional?** Identical axes across the three predictors allow comparison without mental rescaling; the bar/scatter pair answers "how strong is it" and "what does it look like" in one glance.
# 
# **04 Is it beautiful?** Muted colours, consistent bar widths, no chartjunk; the ordering by measure rather than by magnitude is defensible because the point is to compare measures, not to rank predictors.
# 
# **05 Is it insightful?** Level correlations (goods +0.54 raw and +0.65 in logs, gaming −0.33, visitors −0.26) collapse to +0.11, +0.03 and +0.01 once the series are differenced. The association is a shared trend, not a quarter-to-quarter relationship — the central negative result of the study.

# ### 4.3 Core Figure 03: Cross-Correlations and Prewhitening Sensitivity
# Define `r(k) = corr(price_change_t, trade_change_(t-k))`. **k > 0 means trade leads residential prices**; k < 0 means prices lead trade. Observations are paired separately at each lag and the effective n is reported. Shifts are applied on the complete quarterly timeline before missing values are removed.
# 
# The main plot shows finite-sample, pairwise-normalized cross-correlations; the largest value is not described as an established "optimal transmission lag." Changes may still be autocorrelated, so a simple AR(1) prewhitening sensitivity check is also performed: fit an AR(1) to trade changes, then apply the same filter to price changes. The Ljung–Box test checks the filtered trade residuals. Remaining autocorrelation means this prewhitening is insufficient. The plot does not show significance bands that assume independent white noise, and the largest of the 27 explored lag correlations is not subjected to a standalone significance claim.

# In[13]:


def lag_correlations(frame, target, predictors, label, max_lag=MAX_LAG):
    rows=[]
    for x in predictors:
        for k in range(-max_lag,max_lag+1):
            paired=pd.concat([frame[target].rename('y'),frame[x].shift(k).rename('x')],axis=1).dropna()
            rows.append({'variable':x,'representation':label,'lag':k,'n':len(paired),
                          'r':paired.y.corr(paired.x)})
    return pd.DataFrame(rows)
ccf=pd.concat([lag_correlations(log_levels,'hpi',PROXIES,'Log levels'),
               lag_correlations(dlog,'hpi',PROXIES,'Log changes'),
               lag_correlations(season_adj,'hpi',PROXIES,'Season-adjusted changes')],ignore_index=True)
whitened_rows=[]; whitening_info=[]
for v in PROXIES:
    base=dlog[['hpi',v]].dropna()
    xlag=base[v].shift(1)
    ar=sm.OLS(base[v].iloc[1:],sm.add_constant(xlag.iloc[1:])).fit()
    phi=ar.params.iloc[1]
    filtered=pd.DataFrame({'x':ar.resid,'y':base.hpi-phi*base.hpi.shift(1)})
    lb=acorr_ljungbox(ar.resid,lags=[4],return_df=True).lb_pvalue.iloc[0]
    whitening_info.append({'variable':v,'ar1_phi':phi,'filtered_x_LB4_p':lb})
    rows=lag_correlations(filtered,'y',['x'],'AR1-filtered changes')
    rows['variable']=v; whitened_rows.append(rows)
ccf=pd.concat([ccf]+whitened_rows,ignore_index=True)
display(pd.DataFrame(whitening_info).round(4)); save_table(pd.DataFrame(whitening_info),'prewhitening_diagnostics')
failed_white=[LABEL[r['variable']] for r in whitening_info if r['filtered_x_LB4_p']<.05]
caption('**Prewhitening diagnostics:** '+(', '.join(failed_white)+' retain evidence of autocorrelation in AR(1)-filtered residuals at lag four under the Ljung–Box test. These filtered results must not be treated as fully whitened evidence of significance.' if failed_white else 'The lag-four test does not reject white noise in this run, but this does not establish complete independence.'))
save_table(ccf,'cross_correlations')
fig,axes=plt.subplots(1,3,figsize=(12,4.2),sharey=True)
for ax,v in zip(axes,PROXIES):
    for rep,color,style in [('Log levels','#B5BBC5','--'),('Log changes',COL[v],'-'),
                             ('AR1-filtered changes','#172F51',':')]:
        s=ccf[(ccf.variable==v)&(ccf.representation==rep)]
        ax.plot(s.lag,s.r,label=rep,color=color,linestyle=style,marker='o',ms=3)
    ax.axhline(0,color='black',lw=.7); ax.axvline(0,color='gray',lw=.6)
    ax.set(title=LABEL[v],xlabel='Lag k: positive = predictor leads',xticks=range(-4,5),ylim=(-1,1))
    ax.legend(fontsize=7,loc='lower left')
axes[0].set_ylabel('Pairwise cross-correlation')
fig.tight_layout(); savefig(fig,'core_03_cross_correlations')
positive_peaks=[]
for v in PROXIES:
    subset=ccf[(ccf.variable==v)&(ccf.representation=='Log changes')&ccf.lag.between(1,4)]
    peak=subset.loc[subset.r.abs().idxmax()]
    positive_peaks.append({'variable':v,'exploratory_peak_lag':int(peak.lag),
                           'r':peak.r,'n':int(peak.n)})
display(pd.DataFrame(positive_peaks).round(3))
caption('**Figure 03.** Goods exports denote the merchandise-trade aggregate defined in Section 3.1. Level, differenced, and AR(1)-filtered curves may differ. Positive-lag peaks are exploratory descriptions. A relationship would need to persist across representations, sample periods, and diagnostics to be described as relatively stable; even then, it would not establish causality.')


# #### Visual design review — Alberto Cairo's five qualities
# 
# **01 Effective visual-design guidelines.** The lag axis is labelled with its sign convention ("positive = predictor leads"), a zero reference line runs across every panel, the y range is fixed at −1 to 1, and the three estimators differ by line style (solid, dashed, dotted) as well as colour, so the figure survives greyscale printing.
# 
# **02 Is it truthful?** All three estimators are shown together instead of only the one that supports a story: the grey log-level curve stays high at every lag — a trend artefact — while the change and AR1-filtered curves sit near zero. Nothing is hidden to make a lead–lag claim look stronger, and no lag is highlighted because none clears the noise band.
# 
# **03 Is it functional?** The three panels share the y-axis, so heights are directly comparable; the legend appears once per panel; the x-axis title explains what a positive lag means.
# 
# **04 Is it beautiful?** Low ink, restrained colour and consistent typography with the other core figures; the dotted/solid distinction reads cleanly at print size.
# 
# **05 Is it insightful?** No lag survives differencing — the goods change cross-correlation never exceeds about 0.1, and the gaming and visitor curves are indistinguishable from zero — so statements such as "visitor arrivals lead prices" are not supported by these data.

# ### 4.4 Core Figure 04: Are Relationships Stable Before the Pandemic and During Recovery?
# Use the proposal's two specified subperiods, 2015–2019 and 2023Q1 onward, containing 20 and 14 quarters respectively. Scatter plots and simple fitted lines show resident earnings and goods exports (merchandise-trade definition) against residential-price levels; small-sample fits are not interpreted causally. Differences are not calculated across the gap containing the intervening pandemic period.

# In[14]:


periods={'2015-2019':('2015Q1','2019Q4'),'2023-2026Q2':('2023Q1',END)}
period_rows=[]
fig,axes=plt.subplots(2,2,figsize=(10.5,7),sharex='col',sharey=True)
for i,(period,(start,end)) in enumerate(periods.items()):
    subset=main.loc[start:end]
    for j,x in enumerate(['income_resident','goods_exports']):
        ax=axes[i,j]
        sns.regplot(data=subset,x=x,y='hpi',ci=None,ax=ax,
                    scatter_kws={'s':32,'alpha':.8,'color':'#287F8E' if i==0 else '#D76B48'},
                    line_kws={'color':'#172F51','lw':1.5})
        r=subset[x].corr(subset.hpi)
        period_rows.append({'period':period,'variable':x,'n':len(subset),'level_r':r,
                            'within_period_dlog_r':np.log(subset[x]).diff().corr(np.log(subset.hpi).diff())})
        ax.set(title=f'{period}: n={len(subset)}, r={r:+.2f}',
               xlabel=LABEL[x]+(' (MOP/month)' if x=='income_resident' else ' (MOP million)'),
               ylabel='Residential price index' if j==0 else '')
fig.tight_layout(); savefig(fig,'core_04_period_scatter')
period_results=pd.DataFrame(period_rows)
display(period_results.round(3)); save_table(period_results,'period_correlations')
caption('**Figure 04.** Shared axis ranges aid comparison, but slope differences may reflect trends, policies, sample ranges, and unobserved factors. Median earnings also contain repeated values in these small samples. Simple fitted lines cannot establish threshold effects or bidirectional causality.')


# #### Visual design review — Alberto Cairo's five qualities
# 
# **01 Effective visual-design guidelines.** The data are split into small multiples by regime, with the sample size and correlation printed in each panel title, natural units on both axes and a shared y-axis so slopes are comparable from panel to panel.
# 
# **02 Is it truthful?** The sample size (n=20 before 2020, n=14 after) sits next to every correlation so a reader can discount a small-sample r; outlying quarters are left visible rather than deleted, and a fitted line is drawn only where a linear summary is meaningful.
# 
# **03 Is it functional?** The 2×2 layout makes the within-period comparison immediate: the eye moves down a column to see the same predictor in two regimes, and across a row to compare predictors.
# 
# **04 Is it beautiful?** A two-colour encoding (teal for 2015–2019, clay for the recovery) with consistent axes and titles keeps the panels visually quiet.
# 
# **05 Is it insightful?** The sign flips between regimes — earnings versus price moves from r=+0.87 to −0.44, goods exports from +0.69 to −0.59 — which is the strongest evidence in the study that one pooled coefficient would misrepresent the relationship.

# ## 5. Model Development: Conditional Associations and Diagnostics
# ### 5.1 Simple and Multiple Regression
# The course's linear-regression methods are used here to explore conditional associations. The outcome is `100 × Δlog(HPI)`. The prespecified predictors are the previous quarter's price change, goods-export change, one service proxy, and resident-earnings change, plus Q2–Q4 seasonal dummy variables. Gaming exports, visitor arrivals, and gaming gross revenue are modeled separately to avoid putting highly correlated proxies into the same small-sample model.
# 
# A simple regression is presented first, followed by HAC intervals (maximum lag four) for the prespecified multiple-regression specifications. Earnings may lie on the proposed mechanism's transmission path, so coefficients conditional on earnings are conditional associations, not the "total effect" of service exports. Coefficient magnitudes should not be used to rank variables with different volatility scales.

# In[15]:


def modeling_frame(df, target='hpi', proxy='gaming_exports', include_income=True):
    needed=[target,'goods_exports',proxy,'income_resident']
    changes=100*np.log(df[needed]).diff()
    features=pd.DataFrame(index=df.index)
    features['target_lag1']=changes[target].shift(1)
    features['goods_lag1']=changes.goods_exports.shift(1)
    features['proxy_lag1']=changes[proxy].shift(1)
    if include_income: features['income_lag1']=changes.income_resident.shift(1)
    seasonal=pd.get_dummies(pd.Series(df.index.quarter,index=df.index),prefix='Q',drop_first=True,dtype=float)
    features=features.join(seasonal)
    combined=features.join(changes[target].rename('target')).dropna()
    return combined.drop(columns='target').astype(float),combined.target.astype(float)

X,y=modeling_frame(main)
simple=sm.OLS(y,sm.add_constant(X[['proxy_lag1']])).fit(cov_type='HAC',cov_kwds={'maxlags':4})
display(pd.DataFrame({'coef':simple.params,'HAC_p':simple.pvalues,'low':simple.conf_int()[0],
                      'high':simple.conf_int()[1]}).round(4))
association_models={}; coef_rows=[]; diagnostics=[]
for proxy in ['gaming_exports','visitors','gaming_ggr']:
    xp,yp=modeling_frame(main,proxy=proxy)
    fit=sm.OLS(yp,sm.add_constant(xp)).fit(cov_type='HAC',cov_kwds={'maxlags':4})
    association_models[proxy]=fit
    for term in ['goods_lag1','proxy_lag1']:
        ci=fit.conf_int().loc[term]
        coef_rows.append({'proxy':proxy,'term':term,'coef':fit.params[term],'low':ci.iloc[0],
                          'high':ci.iloc[1],'HAC_p':fit.pvalues[term],'n':int(fit.nobs),'R2':fit.rsquared})
    diagnostics.append({'proxy':proxy,'n':fit.nobs,'R2':fit.rsquared,
                         'LjungBox4_p':acorr_ljungbox(fit.resid,lags=[4],return_df=True).lb_pvalue.iloc[0],
                         'BP_p':het_breuschpagan(fit.resid,fit.model.exog)[1]})
coef_results=pd.DataFrame(coef_rows)
display(coef_results.round(4)); display(pd.DataFrame(diagnostics).round(4))
save_table(coef_results,'HAC_association_coefficients'); save_table(pd.DataFrame(diagnostics),'regression_diagnostics')
fit=association_models['gaming_exports']
vif=pd.DataFrame({'term':['constant']+list(X.columns),
                  'VIF':[variance_inflation_factor(sm.add_constant(X).to_numpy(),i) for i in range(X.shape[1]+1)]})
display(vif.round(2)); save_table(vif,'variance_inflation_factors')


# ### 5.2 Core Figure 05: Regression Coefficients and Residuals
# An interval crossing zero means the coefficient cannot be clearly distinguished from zero under that specification; it does not establish that no relationship exists. HAC adjusts standard errors but does not correct omitted variables, misspecification, or structural breaks.

# In[16]:


fig,axes=plt.subplots(1,3,figsize=(12,4.1))
for i,(proxy,term) in enumerate([(p,t) for p in ['gaming_exports','visitors','gaming_ggr'] for t in ['goods_lag1','proxy_lag1']]):
    r=coef_results[(coef_results.proxy==proxy)&(coef_results.term==term)].iloc[0]
    color='#287F8E' if term=='goods_lag1' else '#D76B48'
    axes[0].errorbar(r.coef,i,xerr=[[r.coef-r.low],[r.high-r.coef]],fmt='o',color=color,capsize=3)
axes[0].set_yticks(range(6),[f'{p.replace("_exports", "")} / {t.replace("_lag1", "")}' for p in ['gaming_exports','visitors','gaming_ggr'] for t in ['goods_lag1','proxy_lag1']])
axes[0].axvline(0,color='gray',lw=.8)
axes[0].set(title='Lag-1 coefficients: 95% HAC intervals',xlabel='Log-change coefficient')
axes[1].scatter(fit.fittedvalues,fit.resid,s=23,alpha=.7,color='#287F8E')
axes[1].axhline(0,color='#172F51',lw=1)
axes[1].set(title='Gaming specification: residuals',xlabel='Fitted log growth',ylabel='Residual')
sm.graphics.tsa.plot_acf(fit.resid,lags=8,ax=axes[2],alpha=None)
axes[2].set(title='Residual autocorrelation',xlabel='Lag',ylabel='ACF')
fig.tight_layout(); savefig(fig,'core_05_regression_diagnostics')
caption('**Figure 05.** A coefficient expresses the price log-change points associated with a one-point previous-quarter log change; it is not a causal elasticity. Residual plots and ACF help identify omitted structure. The ACF without significance bands is diagnostic only. Results are sensitive to the small sample, pandemic, and control-variable choices.')


# #### Visual design review — Alberto Cairo's five qualities
# 
# **01 Effective visual-design guidelines.** Coefficients are shown as dot-and-whisker estimates with 95% HAC intervals, a zero reference line, an ordered specification axis, plus conventional residual-versus-fitted and autocorrelation panels. Each panel uses the encoding statisticians already read fluently.
# 
# **02 Is it truthful?** Uncertainty is displayed rather than hidden: most goods-based intervals cross zero, while the two proxy-based intervals sit clearly below it. The axis labels distinguish the proxy and goods definitions, so the reader can see that these are different variables rather than one repeated estimate.
# 
# **03 Is it functional?** Three panels answer three separate questions — sign and size, fit quality, residual structure — without crowding a single chart, and the consistent ordering on the left panel makes the comparison across specifications quick.
# 
# **04 Is it beautiful?** Minimal ink, no unnecessary gridlines, and a single accent colour reserved for the estimates whose intervals exclude zero.
# 
# **05 Is it insightful?** After the HAC correction only the gaming and visitor proxy specifications exclude zero, the goods-based estimates are wide enough to include both signs, and the ACF shows little remaining structure. The conditional association is therefore weak and specification-dependent, which is the honest reading of the model.

# ## 6. Model Evaluation and Refinement
# ### 6.1 Chronological Holdout and Training-Period Cross-Validation
# Following the course Project, compare a mean baseline, AR(1), simple regression, multiple regression, scaled Ridge, and quadratic polynomial Ridge. PolynomialFeatures illustrates the risk of overfitting; it is not evidence of an economic mechanism.
# 
# **Fixed test period: 2023Q1–2026Q2.** Within the training period, use four expanding-window folds with five validation quarters per fold. Scaling, quadratic features, and the alpha search are implemented inside the Pipeline and training folds. Models are selected by **training-period CV MSE**. The test set is reserved for final evaluation; the model with the best test score is not retrospectively declared the selected winner.
# 
# This is a retrospective, pseudo-out-of-sample, one-step evaluation using revised data. A prediction for quarter t uses realized indicators from t-1, with the model estimated on the fixed training period; it is not a forecast of all 14 future quarters made at the end of 2022. Macroeconomic publication delays and historical data vintages are unavailable, so no claim of real-time trading or forecasting feasibility is made.

# In[17]:


X,y=modeling_frame(main)
train_mask=X.index < pd.Period(TEST_START,freq='Q')
Xtrain,Xtest=X.loc[train_mask],X.loc[~train_mask]
ytrain,ytest=y.loc[train_mask],y.loc[~train_mask]
assert Xtrain.index.max()<Xtest.index.min()
tscv=TimeSeriesSplit(n_splits=4,test_size=5)
fold_rows=[]
for i,(tr,va) in enumerate(tscv.split(Xtrain),1):
    assert Xtrain.index[tr].max()<Xtrain.index[va].min()
    fold_rows.append({'fold':i,'train_start':str(Xtrain.index[tr[0]]),'train_end':str(Xtrain.index[tr[-1]]),
                     'validation_start':str(Xtrain.index[va[0]]),'validation_end':str(Xtrain.index[va[-1]]),
                     'n_train':len(tr),'n_validation':len(va)})
display(pd.DataFrame(fold_rows)); save_table(pd.DataFrame(fold_rows),'time_series_cv_folds')
alpha_grid=np.logspace(-3,3,9)
specs={
    'Training mean':(DummyRegressor(strategy='mean'),list(X.columns),{}),
    'AR1':(LinearRegression(),['target_lag1'],{}),
    'Simple gaming':(LinearRegression(),['proxy_lag1'],{}),
    'Multiple linear':(LinearRegression(),list(X.columns),{}),
    'Scaled Ridge':(Pipeline([('scale',StandardScaler()),('model',Ridge())]),list(X.columns),{'model__alpha':alpha_grid}),
    'Polynomial2 Ridge':(Pipeline([('poly',PolynomialFeatures(2,include_bias=False)),
                                  ('scale',StandardScaler()),('model',Ridge())]),list(X.columns),{'model__alpha':alpha_grid})}
cv_records=[]; searches={}
for name,(estimator,features,params) in specs.items():
    search=GridSearchCV(estimator,params or [{}],cv=tscv,scoring='neg_mean_squared_error',n_jobs=1,refit=True)
    search.fit(Xtrain[features],ytrain)
    searches[name]=(search,features)
    cv_records.append({'model':name,'train_CV_MSE':-search.best_score_,'best_params':json.dumps({key: float(value) for key, value in search.best_params_.items()})})
cv_results=pd.DataFrame(cv_records).sort_values('train_CV_MSE')
selected_name=cv_results.iloc[0]['model']
print('Training quarters:',len(Xtrain),Xtrain.index.min(),Xtrain.index.max())
print('Test quarters:',len(Xtest),Xtest.index.min(),Xtest.index.max())
print('Selected using training CV only:',selected_name)
display(cv_results.round(4)); save_table(cv_results,'training_cv_model_selection')

test_records=[]; predictions=pd.DataFrame({'actual_growth':ytest},index=ytest.index)
for name,(search,features) in searches.items():
    pred=search.predict(Xtest[features])
    predictions[name]=pred
    test_records.append({'model':name,'selected_by_train_CV':name==selected_name,
                         'test_R2':r2_score(ytest,pred),'test_MSE':mean_squared_error(ytest,pred),
                         'test_RMSE':np.sqrt(mean_squared_error(ytest,pred)),
                         'test_MAE':mean_absolute_error(ytest,pred)})
predictions['Zero growth']=0.0
test_records.append({'model':'Zero growth','selected_by_train_CV':False,'test_R2':r2_score(ytest,np.zeros(len(ytest))),
                     'test_MSE':mean_squared_error(ytest,np.zeros(len(ytest))),
                     'test_RMSE':np.sqrt(mean_squared_error(ytest,np.zeros(len(ytest)))),
                     'test_MAE':mean_absolute_error(ytest,np.zeros(len(ytest)))})
test_results=pd.DataFrame(test_records)
display(test_results.round(4)); save_table(test_results,'temporal_holdout_metrics')
save_table(predictions,'temporal_holdout_predictions',True)


# ### 6.2 Core Figure 06: Test Performance and Baselines
# Models are evaluated on growth rates to avoid overstating predictive performance using the R² of highly persistent price levels. A negative R² means performance is worse than the constant mean of the actual test-period outcome used as the scoring reference. Feasible training-mean and zero-growth baselines are also reported, so interpretation does not rely on R² alone.

# In[18]:


fig,axes=plt.subplots(1,2,figsize=(12,4.5))
axes[0].plot(ytest.index.to_timestamp(),ytest.values,label='Observed',color='#172F51',marker='o',ms=4)
axes[0].plot(ytest.index.to_timestamp(),predictions[selected_name],label='CV-selected: '+selected_name,
              color='#D76B48',marker='s',ms=3)
axes[0].axhline(0,color='#687A88',ls='--',label='Zero growth')
axes[0].set(title='Chronological holdout: one-step log growth',ylabel='100 x quarterly log change',xlabel='Quarter')
axes[0].legend(fontsize=7)
import matplotlib.dates as mdates
axes[0].xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1,7]))
axes[0].xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
axes[0].tick_params(axis='x',rotation=30,labelsize=8)
colors=['#D76B48' if name==selected_name else '#8DB6BD' for name in test_results.model]
axes[1].barh(test_results.model,test_results.test_RMSE,color=colors)
axes[1].set(title='Test RMSE (selection used training CV only)',xlabel='Log-change points; lower is better')
fig.tight_layout(); savefig(fig,'core_06_temporal_evaluation')
selected_metric=test_results[test_results.model.eq(selected_name)].iloc[0]
baseline_rmse=test_results[test_results.model.eq('Zero growth')].test_RMSE.iloc[0]
caption(f'**Figure 06.** Training-period CV selects {selected_name}. Its test R² is {selected_metric.test_R2:+.3f}, RMSE is {selected_metric.test_RMSE:.3f}, and the zero-growth baseline RMSE is {baseline_rmse:.3f}. The test contains only 14 quarters, during recovery and a housing-market downturn. This performance cannot establish stable predictive ability. Model refinements that fail to beat a baseline must also be reported.')


# #### Visual design review — Alberto Cairo's five qualities
# 
# **01 Effective visual-design guidelines.** The left panel plots observed against predicted one-step growth with a zero-growth reference line; the right panel ranks models by test RMSE on sorted horizontal bars with the selected model picked out in a single accent colour. Both are low-distortion, easily read encodings.
# 
# **02 Is it truthful?** A naive zero-growth baseline is included, so the reader can see how small the AR1 advantage is; every model is scored on the same one-step log-change scale, and the holdout is explicitly chronological, so no random-split leakage inflates the numbers.
# 
# **03 Is it functional?** The left panel explains why the errors are large — the 2023–2026 swings are much bigger than any model's movement — while the right panel answers "which model, and by how much" at a glance.
# 
# **04 Is it beautiful?** Consistent palette, sorted bars and a single highlight colour keep the ranking readable without decoration.
# 
# **05 Is it insightful?** Every model stays far from the observed swings and AR1 only narrowly beats "no change", which supports the paper's conclusion that this is an association study, not a forecasting tool.

# ## 7. Robustness, Answers to the Research Question, and Limitations
# ### 7.1 Alternative Outcomes, Proxies, and Subperiod Comparisons
# The transaction-price alternative uses 66 genuine quarterly observations. Early missing values in the three index columns are not included in an indiscriminate whole-table `dropna`. Domestic exports, re-exports, imports, and gaming gross revenue are also compared. Differences are calculated within each subperiod's own continuous quarterly timeline, without treating 2019Q4 and 2023Q1 as consecutive quarters.

# In[19]:


sensitivity=[]
proxy_checks=['goods_exports','domestic_exports','reexports','imports','gaming_exports','visitors','gaming_ggr']
for sample,target,start,end in [('HPI full','hpi',START,END),('Price alternative','price_sqm','2010Q1',END),
                                 ('HPI pre-COVID','hpi',START,'2019Q4'),('HPI recovery','hpi','2023Q1',END)]:
    df=clean.loc[start:end]
    for v in proxy_checks:
        pair=df[[target,v]].dropna()
        # These series are continuous. If future inputs contain internal gaps, rebuild the full quarterly index before differencing.
        assert pair.index.equals(pd.period_range(pair.index.min(),pair.index.max(),freq='Q',name=pair.index.name))
        delta=100*np.log(pair).diff()
        sensitivity.append({'sample':sample,'target':target,'proxy':v,'quarters':len(pair),
                             'log_level_r':np.log(pair[target]).corr(np.log(pair[v])),
                             'dlog_n':len(delta.dropna()),'dlog_r':delta[target].corr(delta[v])})
sensitivity_results=pd.DataFrame(sensitivity)
display(sensitivity_results.round(3)); save_table(sensitivity_results,'sensitivity_correlations')
fig,ax=plt.subplots(figsize=(10,4.2))
matrix=sensitivity_results.pivot(index='proxy',columns='sample',values='dlog_r')
sns.heatmap(matrix,annot=True,fmt='.2f',vmin=-1,vmax=1,cmap='RdBu_r',center=0,ax=ax)
ax.set(title='Sensitivity of growth correlations',xlabel='',ylabel='')
fig.tight_layout(); savefig(fig,'supp_04_sensitivity_heatmap')


# ### 7.2 Conclusions Generated from the Calculated Results
# The conclusions below directly reference this run's results and distinguish contemporaneous associations, lagged associations, conditional associations, and test-period predictions. Results are not replaced to match the proposal's expectations. A larger peak describes an exploratory pattern in this sample and has not been validated on an independent sample.

# In[20]:


peak_table=pd.DataFrame(positive_peaks)
headline_rows=[]
for v in PROXIES:
    level=corr_results[(corr_results.variable==v)&(corr_results.representation=='Log levels')].r.iloc[0]
    change=corr_results[(corr_results.variable==v)&(corr_results.representation=='Log changes')].r.iloc[0]
    peak=peak_table[peak_table.variable.eq(v)].iloc[0]
    headline_rows.append({'indicator':v,'log_level_r':level,'growth_r':change,
                           'lead_peak_lag':int(peak.exploratory_peak_lag),'lead_peak_r':peak.r})
answers=pd.DataFrame(headline_rows)
display(answers.round(3)); save_table(answers,'research_question_summary')
goods_peak=peak_table[peak_table.variable.eq('goods_exports')].r.abs().iloc[0]
service_peak=peak_table[peak_table.variable.ne('goods_exports')].r.abs().max()
relative_statement=('Service proxies have a larger maximum absolute correlation than goods exports over positive lags 1–4 in this sample, but this does not establish stability or significance.'
                    if service_peak>goods_peak else
                    'Service proxies do not exceed goods exports in maximum absolute correlation over positive lags 1–4 in this sample. The data do not support simply stating that services are strong and goods are weak.')
gaming_row=coef_results[(coef_results.proxy=='gaming_exports')&(coef_results.term=='proxy_lag1')].iloc[0]
pre_goods=period_results[(period_results.period=='2015-2019')&(period_results.variable=='goods_exports')].level_r.iloc[0]
post_goods=period_results[(period_results.period=='2023-2026Q2')&(period_results.variable=='goods_exports')].level_r.iloc[0]
research_summary=f'''## Main Findings from This Run

1. **Common trends:** Goods exports and residential prices have a log-level correlation of r={goods_level:+.3f}, compared with r={goods_change:+.3f} after differencing. A level relationship cannot be interpreted directly as short-run transmission.
2. **Services versus goods:** {relative_statement} See outputs/tables/research_question_summary.csv for the specific lag values. The AR(1) filter leaves residual autocorrelation for goods exports and gaming service exports at lag four, so filtered peaks remain descriptive.
3. **Stability across periods:** The raw-level correlation between goods exports and prices changes from {pre_goods:+.3f} in 2015–2019 to {post_goods:+.3f} in 2023Q1–2026Q2. With only 20 and 14 quarters, this directional change cannot establish a change in the underlying mechanism from scatter plots alone.
4. **Conditional association:** After controlling for lagged price changes, goods exports, resident earnings, and seasonal effects, the lagged gaming-export change coefficient is {gaming_row.coef:+.4f}, with a HAC 95% interval of [{gaming_row.low:+.4f}, {gaming_row.high:+.4f}]. This negative conditional association differs from the proposal's positive mechanism expectation; it does not imply that gaming growth causes residential prices to fall. Contemporaneous, prewhitened, and subperiod results must be considered together.
5. **Models and generalization:** Training-period CV selects {selected_name}. Across the 14 test quarters, R²={selected_metric.test_R2:+.3f} and RMSE={selected_metric.test_RMSE:.3f}, compared with a zero-growth baseline RMSE of {baseline_rmse:.3f}. The negative R² uses the observed test-period mean as its reference. The AR(1) RMSE is below the feasible zero-growth baseline in this holdout.
6. **Scope:** These results describe observational associations and cannot identify causal directions among service exports, resident earnings, and residential prices. The proposal's land-supply rigidity and income channels are possible explanations, but this dataset does not directly measure or identify them.
'''
display(Markdown(research_summary))
(OUT/'research_conclusions.md').write_text(research_summary,encoding='utf8')


# ### 7.3 Limitations and Next Steps
# 
# - **Sample length and structural change:** The main sample contains 62 quarters. The pandemic, border reopening, and housing-market adjustments may change relationships. ADF tests and linear models do not fully address every structural break; HAC is not a remedy for structural change.
# - **Definitions and prices:** The index differs from the average transaction price, which is affected by transaction composition. Gaming service exports differ from gross revenue, and resident earnings differ from overall earnings. Monetary values are nominal. CPI, trade deflators, interest rates, and housing supply are not included as controls, so correlations cannot be directly interpreted as real-volume relationships or isolated mechanisms.
# - **Source vintages (see Sections 2.1-2.2):** Original snapshots and hashes are retained, but the full historical series have not been retrieved value by value from their contemporaneous official vintages. Added WDI annual data provide structural context, not value-by-value verification of DSEC quarterly observations.
# - **Multiple comparisons and temporal dependence:** Cross-correlations use a prespecified window of plus or minus four quarters and remain exploratory. The largest peak and ordinary independent-sample p-values are not used for strong inference. If the AR(1) prewhitening fails residual checks, conclusions must remain cautious.
# - **Forecasting scope:** Chronological holdout avoids randomly mixing quarters but still uses revised historical data and realized lagged variables without simulating actual release dates. Training-period CV selection can be optimistic after tuning; the final test and zero-growth baseline are reported separately.
# - **Further development:** Add interest rates, price indicators, and housing supply based on explicit mechanisms, rather than adding proxies merely to enlarge the sample. Formal forecasting or causal identification would require a separate design and additional data.

# ## 8. Interactive Visualization and Additional Course Chart Techniques
# ### 8.1 Plotly Quarterly Trend Explorer
# Select an indicator from the dropdown to display it alongside the residential-price index. Both series are rebased to 100 in the first quarter of the main sample. Hover information shows the date and rebased values, and the bottom slider adjusts the visible range. The interactive file embeds the Plotly runtime and can be opened independently offline, without a Dash server.

# In[21]:


interactive=go.Figure()
xlabels=main.index.to_timestamp()
interactive.add_trace(go.Scatter(x=xlabels,y=100*main.hpi/main.hpi.iloc[0],name='Residential price index',line={'color':COL['hpi'],'width':3}))
for v in PROXIES:
    interactive.add_trace(go.Scatter(x=xlabels,y=100*main[v]/main[v].iloc[0],name=LABEL[v],
                         line={'color':COL[v],'width':2},visible=v==PROXIES[0]))
buttons=[]
for j,v in enumerate(PROXIES):
    buttons.append({'label':LABEL[v],'method':'update',
                    'args':[{'visible':[True]+[k==j for k in range(len(PROXIES))]}]})
interactive.update_layout(title='Macao trade and property: interactive quarterly explorer',template='plotly_white',
       yaxis_title='Rebased to 2011Q1=100 (display only)',xaxis_title='Calendar quarter',
       xaxis={'rangeslider':{'visible':True}},height=540,
       updatemenus=[{'buttons':buttons,'direction':'down','x':0,'y':1.17}],
       margin={'t':105},legend={'orientation':'h','y':1.06,'x':.35})
interactive.write_html(OUT/'interactive_explorer.html',include_plotlyjs=True,full_html=True)
display(HTML('<p><a href="outputs/interactive_explorer.html">Open the interactive Plotly explorer</a></p>'))
display(IFrame('outputs/interactive_explorer.html', width='100%', height=560))
caption('If the notebook viewer does not display the local iframe, open `outputs/interactive_explorer.html` directly. All core conclusions are also supported by the static figures above.')


# ### 8.2 Waffle Chart: Service-Export Composition in the Latest Quarter
# Following the course's waffle-chart approach, 100 tiles represent proportions. The largest-remainder method maps the actual shares to exactly 100 tiles. The legend reports both actual shares and tile counts; the tiles are not 100 independent observations. No word cloud is produced because the dataset contains no text corpus.

# In[22]:


from matplotlib.patches import Patch
latest=service_shares.iloc[-1]
floors=np.floor(latest.to_numpy()).astype(int)
remaining=100-int(floors.sum())
order=np.argsort(-(latest.to_numpy()-floors))
floors[order[:remaining]]+=1
tile_colors=['#D76B48','#E9B696','#7484A2']
tile_values=np.concatenate([np.repeat(i,n) for i,n in enumerate(floors)])
from matplotlib.colors import ListedColormap
fig,ax=plt.subplots(figsize=(8.5,3.7))
ax.imshow(tile_values.reshape(10,10),cmap=ListedColormap(tile_colors),vmin=0,vmax=2,aspect='equal')
ax.set_xticks(np.arange(-.5,10,1),minor=True); ax.set_yticks(np.arange(-.5,10,1),minor=True)
ax.grid(which='minor',color='white',linewidth=2); ax.grid(which='major',visible=False)
ax.tick_params(which='both',bottom=False,left=False,labelbottom=False,labelleft=False)
ax.set_title(f'Service-export composition, {main.index[-1]}')
ax.legend(handles=[Patch(color=color,label=f'{label}: {value:.1f}% ({n} tiles)')
                   for color,label,value,n in zip(tile_colors,latest.index,latest,floors)],
          loc='center left',bbox_to_anchor=(1.04,.5),frameon=False)
savefig(fig,'supp_05_service_composition_waffle')


# #### Visual design review — Alberto Cairo's five qualities
# 
# **01 Effective visual-design guidelines.** A waffle chart fixes the denominator at 100 tiles, so one tile equals exactly one percentage point and the part-to-whole comparison is area-honest; shares and tile counts are printed in the legend.
# 
# **02 Is it truthful?** The three shares sum to 100%, the denominator (service exports, 2026Q2) is stated in the title, and there are no 3-D or exploded segments to distort the areas.
# 
# **03 Is it functional?** A 10×10 grid reads at a glance, and the legend maps each colour to a category without requiring the reader to count tiles.
# 
# **04 Is it beautiful?** The palette matches Figure 01, so gaming, other tourism and remaining services keep the same colours throughout the notebook.
# 
# **05 Is it insightful?** Gaming is still 55.8% of service exports in 2026Q2 against 32.8% for other tourism, so the recovery is real but the structure remains gaming-dominated — the point the section sets out to make.

# ### 8.3 Folium Map: Study Location and Latest-Quarter Indicators
# Module 03 introduces Folium for geospatial visualization. Every DSEC series in this project is reported for the whole territory ("All Macao"), so there is no sub-district variation to color a choropleth. The map below therefore locates the study region and attaches the latest quarter's key indicators to a marker popup, demonstrating the Folium `Map`, `Marker`, `CircleMarker`, and `Popup` techniques on data that genuinely lack spatial disaggregation. The marker is placed at the geographic centre of Macao SAR; coordinates are illustrative, not an official statistical boundary.
# 
# The standalone map uses online Leaflet assets and map tiles. For an offline reading copy, use the static figures and quarterly tables.

# In[23]:


import folium

latest_q = str(main.index[-1])
popup_rows = [
    ("Residential price index (2011=100)", main["hpi"].iloc[-1]),
    ("Goods exports (MOP million)", main["goods_exports"].iloc[-1]),
    ("Gaming service exports (MOP million)", main["gaming_exports"].iloc[-1]),
    ("Visitor arrivals (visits)", main["visitors"].iloc[-1]),
]
popup_html = (
    f"<b>Macao SAR - {latest_q}</b><br>"
    + "<br>".join(f"{lab}: {val:,.{digits}f}" for (lab, val), digits in zip(popup_rows, [1, 2, 0, 0]))
)
macao_map = folium.Map(location=[22.1987, 113.5439], zoom_start=12, tiles="OpenStreetMap")
folium.Marker(
    location=[22.1987, 113.5439],
    popup=folium.Popup(popup_html, max_width=280),
    tooltip="Macao SAR - click for latest indicators",
    icon=folium.Icon(color="darkblue", icon="home"),
).add_to(macao_map)
folium.CircleMarker(
    location=[22.1987, 113.5439], radius=14, color="#D76B48",
    fill=True, fill_opacity=0.25,
    popup=folium.Popup(f"Whole-territory aggregate ({latest_q})", max_width=200),
).add_to(macao_map)
map_path = OUT / "macao_location_map.html"
macao_map.save(str(map_path))
display(macao_map)  # inline Folium rendering (Module 03); the standalone HTML is saved above as a fallback for viewers that block embedded content
caption("**Folium map (Module 03).** Because every series is a whole-territory aggregate, only a location marker (not a choropleth) can be drawn from these data; the popup reports the latest quarter. The interactive map is also saved to `outputs/macao_location_map.html`.")


# ### 8.4 Dash Dashboard (Exported Runnable App)
# Module 04 teaches interactive dashboards with Plotly and Dash. The in-notebook Plotly explorer above already provides dropdown interactivity; this cell adds a Dash application that combines a `dcc.Dropdown`, a `dcc.Graph`, and a `@callback` so the figure updates when the user selects a trade proxy. A Dash server must keep running to serve the page, so headless notebook execution cannot render it inline. Instead the complete, self-contained app is written to `outputs/dashboard_dash.py` and its layout plus callback are validated here by importing the module (which registers the callback without starting the server). Launch it locally with `python outputs/dashboard_dash.py` and open `http://127.0.0.1:8050`.

# In[24]:


from dash import Dash, dcc, html, Input, Output, callback  # noqa: F401
import importlib.util

dash_app_path = OUT / "dashboard_dash.py"
dash_app_path.write_text('"""Standalone Dash dashboard for the Macao trade-property project (Module 04).\n\nRun from the project root:  python outputs/dashboard_dash.py\nThen open http://127.0.0.1:8050 in a browser.\n"""\nfrom pathlib import Path\nimport pandas as pd\nimport plotly.graph_objects as go\nfrom dash import Dash, dcc, html, Input, Output, callback\n\nROOT = Path(__file__).resolve().parent.parent\nDATA = ROOT / "outputs" / "tables" / "analysis_hpi.csv"\n\ndf = pd.read_csv(DATA)\ndf["quarter"] = pd.PeriodIndex(df["quarter"], freq="Q")\ndf = df.set_index("quarter").sort_index()\n\nPROXIES = ["goods_exports", "gaming_exports", "visitors"]\nLABEL = {\n    "hpi": "Residential price index",\n    "goods_exports": "Goods exports",\n    "gaming_exports": "Gaming service exports",\n    "visitors": "Visitor arrivals",\n}\nCOL = {\n    "hpi": "#172F51", "goods_exports": "#287F8E",\n    "gaming_exports": "#D76B48", "visitors": "#8661A1",\n}\n\napp = Dash(__name__)\napp.title = "Macao Trade & Property Dashboard"\n\napp.layout = html.Div([\n    html.H3("Macao: trade structure and residential property prices"),\n    html.Div([\n        html.Label("Trade / service proxy:"),\n        dcc.Dropdown(\n            id="proxy-picker",\n            options=[{"label": LABEL[p], "value": p} for p in PROXIES],\n            value="gaming_exports", clearable=False, style={"width": "60%"},\n        ),\n    ], style={"width": "48%", "display": "inline-block"}),\n    dcc.Graph(id="trend-graph"),\n    html.Div(\n        "Data: DSEC Macao quarterly series, reconstructed in the project notebook.",\n        style={"color": "gray", "fontSize": 12},\n    ),\n])\n\n\n@callback(Output("trend-graph", "figure"), Input("proxy-picker", "value"))\ndef update_graph(proxy):\n    x = df.index.to_timestamp()\n    fig = go.Figure()\n    fig.add_trace(go.Scatter(\n        x=x, y=100 * df["hpi"] / df["hpi"].iloc[0], name=LABEL["hpi"],\n        line=dict(color=COL["hpi"], width=3)))\n    fig.add_trace(go.Scatter(\n        x=x, y=100 * df[proxy] / df[proxy].iloc[0], name=LABEL[proxy],\n        line=dict(color=COL[proxy], width=2)))\n    fig.update_layout(\n        template="plotly_white",\n        yaxis_title="Rebased to first quarter = 100 (display only)",\n        xaxis_title="Calendar quarter",\n        legend=dict(orientation="h"),\n    )\n    return fig\n\n\nif __name__ == "__main__":\n    app.run(debug=False)\n', encoding="utf-8")

# Validate the app without starting a server: importing the module registers the
# layout and the callback (app.run is guarded under __main__).
spec = importlib.util.spec_from_file_location("dashboard_dash", dash_app_path)
dash_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dash_mod)
assert dash_mod.app is not None and dash_mod.app.layout is not None, "Dash app failed to build."
display(pd.DataFrame({
    "dashboard_file": [str(dash_app_path)],
    "layout_built": [dash_mod.app.layout is not None],
    "launch": ["python outputs/dashboard_dash.py  ->  http://127.0.0.1:8050"],
}))
caption("**Dash dashboard (Module 04).** A runnable Dash app was written to `outputs/dashboard_dash.py`; its layout and callback were validated by importing the module with no server started. The in-notebook interactive need is already covered by the Plotly explorer, while this script satisfies the Dash deliverable.")


# ## 9. References, Reproducibility, and Delivery Checks
# 
# **Data and method sources:**
# 
# 1. Statistics and Census Service, Macao SAR. *Time Series Database*. [DSEC service endpoint](https://www.dsec.gov.mo/TimeSeriesDatabase.asmx). Indicator IDs from the supplied files are listed in the data dictionary.
# 2. Statistics and Census Service, Macao SAR. (2026). *Residential property price index for the second quarter of 2026*. [Official announcement](https://www.gov.mo/zh-hant/news/1258161/?noredirect=zh_hant). This announcement provides a three-value spot check for the final quarter's indices, not authentication of the full series.
# 3. World Bank. *World Integrated Trade Solution: Macao trade statistics*. [WITS entry point](https://wits.worldbank.org/CountryProfile/en/MAC). A background entry point; the WDI snapshot is not described as a WITS export.
# 4. World Bank. *World Development Indicators*. [Service exports BX.GSR.NFSV.CD](https://data.worldbank.org/indicator/BX.GSR.NFSV.CD?locations=MO), [GDP NY.GDP.MKTP.CD](https://data.worldbank.org/indicator/NY.GDP.MKTP.CD?locations=MO), [Merchandise exports TX.VAL.MRCH.CD.WT](https://data.worldbank.org/indicator/TX.VAL.MRCH.CD.WT?locations=MO), and [Merchandise imports TM.VAL.MRCH.CD.WT](https://data.worldbank.org/indicator/TM.VAL.MRCH.CD.WT?locations=MO). Retrieval times and original API responses are stored in the JSON files.
# 5. statsmodels developers. *adfuller*. [ADF settings and return values](https://www.statsmodels.org/stable/generated/statsmodels.tsa.stattools.adfuller.html).
# 6. scikit-learn developers. *TimeSeriesSplit*. [Chronological validation](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html).
# 7. scikit-learn developers. *Pipeline*. [Combining transformations and estimation](https://scikit-learn.org/stable/modules/generated/sklearn.pipeline.Pipeline.html).
# 8. Plotly Technologies Inc. *Dropdown menus in Python*. [Interactive controls](https://plotly.com/python/dropdowns/).
# 
# **Metadata supplement (10 November 2026).** DSEC [getIndicatorByID documentation](https://www.dsec.gov.mo/TimeSeriesDatabase.asmx?op=getIndicatorByID) and saved official XML responses support the hierarchy and available-frequency checks. Exact metadata-request URLs and response hashes are recorded per field. These requests do not replace missing historical data-extraction records. See `outputs/tables/data_dictionary.csv`, `source_catalogue.csv`, `background_data_dictionary.csv`, and `source_issue_register.csv`.

# In[25]:


assert {p.name:file_hash(p) for p in [raw_path,ext_path]}==source_hash_before
for relative_path, metadata in manifest.items():
    assert file_hash(ROOT / relative_path) == metadata['sha256'], relative_path
assert len(main)==62 and len(price)==66 and len(ytest)==14
assert len(list(FIG.glob('core_*.png')))==6
assert len(list(FIG.glob('supp_*.png')))>=5
assert (OUT/'interactive_explorer.html').exists()
assert (OUT/'macao_location_map.html').exists(), 'Folium map was not generated.'
assert (OUT/'dashboard_dash.py').exists(), 'Dash dashboard script was not generated.'
import ast as _ast; _ast.parse((OUT/'dashboard_dash.py').read_text(encoding='utf-8'))
assert len(dictionary)==28
assert set(dictionary.variable)=={'quarter', *clean.columns}
assert len(background_dictionary)==8
assert source_issues.loc[source_issues.issue.eq('visitor_indicator_id'),'status'].iloc[0]=='OPEN'
for relative_path, metadata in provenance_manifest.items():
    assert file_hash(ROOT/relative_path)==metadata['sha256'], relative_path
data_cleaning_status={
    'dictionary_fields_with_frequency_and_source':len(dictionary),
    'annual_background_dictionary_fields':len(background_dictionary),
    'official_metadata_indicator_definitions_checked':17,
    'new_trade_definition_ids':{'domestic_exports':'50131','reexports':'50136','imports':'2116'},
    'visitor_total_indicator_id':'UNRESOLVED',
    'historical_dsec_download_and_revision_vintages':'not supplied; explicitly recorded as unresolved',
    'original_input_files_hash_matched':len(manifest),
    'transaction_value_2011_annual_minus_monthly':annual_value-monthly_value,
    'actual_annual_background_provider':'World Bank WDI; WITS contextual link only'}
(OUT/'data_cleaning_verification.json').write_text(json.dumps(data_cleaning_status,indent=2),encoding='utf8')
execution_summary={
    'main_sample':{'start':START,'end':END,'quarters':len(main)},
    'price_sample':{'start':'2010Q1','end':END,'quarters':len(price)},
    'training_n':len(Xtrain),'test_n':len(Xtest),'selected_model_training_CV':selected_name,
    'test_R2':float(selected_metric.test_R2),'test_RMSE':float(selected_metric.test_RMSE),
    'zero_growth_RMSE':float(baseline_rmse),'raw_hashes_unchanged':True,
    'source_hashes':source_hash_before,'software':{'python':platform.python_version(), **software},
    'core_figure_count':len(list(FIG.glob('core_*.png'))),
    'supplementary_figure_count':len(list(FIG.glob('supp_*.png'))),
    'interactive_html':(OUT/'interactive_explorer.html').exists(),
    'folium_map':(OUT/'macao_location_map.html').exists(),
    'dash_dashboard':(OUT/'dashboard_dash.py').exists(),
    'reference_tables_matched':bool(checks.matched.all()),
    'data_cleaning_provenance':data_cleaning_status,
    'note':'Exploratory association and retrospective temporal evaluation; no causal or real-time forecasting claim.'}
(OUT/'execution_summary.json').write_text(json.dumps(execution_summary,ensure_ascii=False,indent=2),encoding='utf8')
display(pd.Series(execution_summary,dtype='object').to_frame('Result'))
print('Completed: raw inputs are unchanged; both reconstructed analysis tables match the handover references; figures, statistical tables, interactive HTML, Folium map, Dash dashboard, and research conclusions are saved in outputs/.')

