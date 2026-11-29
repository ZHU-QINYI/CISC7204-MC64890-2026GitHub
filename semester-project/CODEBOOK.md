# Codebook — Trade Structure and Residential Property Prices in Macao

**CISC7204 · Class C · Team 02 · Final project archive**

This codebook explains the analysis datasets, the meaning and source of every field, the
transformation rules applied before modelling, the missing-data conventions, and where in
the notebook each value is produced. The machine-readable registry behind it is
`outputs/tables/data_dictionary.csv` (28 fields × 31 attributes, including source agency,
dataset, URL, indicator ID and aggregation rule).

## 1. Unit of analysis

| Item | Definition |
|---|---|
| Unit | One row = one calendar quarter of Macao |
| Primary dataset | `outputs/tables/analysis_hpi.csv` — 2011Q1 to 2026Q2, 62 rows × 28 fields |
| Sensitivity dataset | `outputs/tables/analysis_price.csv` — 2010Q1 to 2026Q2, 66 rows × 28 fields |
| Population | Aggregate territory-level series, not a panel of regions or individuals |
| Time index | `quarter` key (`YYYYQn`), sortable and used for all joins |

## 2. Variables

### 2.1 Residential prices (DSEC)

| Variable | Unit | Description |
|---|---|---|
| `hpi` | index, 2011=100 | Overall residential price index — the outcome of the study |
| `hpi_existing` | index, 2011=100 | Price index for existing units |
| `hpi_presale` | index, 2011=100 | Price index for pre-sale units |
| `price_sqm` | MOP per square metre | Average transaction price per square metre; newer series where available, older series as fallback |

### 2.2 Household income (DSEC)

| Variable | Unit | Description |
|---|---|---|
| `income_total` | MOP per month | Median monthly employment earnings, overall population |
| `income_resident` | MOP per month | Median monthly employment earnings, resident workers only |

The two series are kept separate; they are never spliced, because they describe different
populations.

### 2.3 Service exports and tourism (DSEC, expenditure-side GDP)

| Variable | Unit | Description |
|---|---|---|
| `gaming_exports` | MOP million | Gaming service exports, current prices |
| `other_tourism_exports` | MOP million | Other tourism service exports, current prices |
| `tourism_exports` | MOP million | Non-resident consumption expenditure |
| `service_exports` | MOP million | Total service exports |

### 2.4 Goods trade (DSEC external merchandise trade statistics)

| Variable | Unit | Description |
|---|---|---|
| `domestic_exports` | MOP million | Domestic exports |
| `reexports` | MOP million | Re-exports |
| `imports` | MOP million | Total imports, all origins |
| `goods_exports` | MOP million | Domestic exports + re-exports (derived) |
| `goods_trade_balance` | MOP million | Goods exports − imports (derived) |

### 2.5 Real-activity series (DSEC)

| Variable | Unit | Description |
|---|---|---|
| `visitors` | persons (arrivals) | Visitor arrivals, monthly counts aggregated to quarters |
| `gaming_ggr` | MOP million | Gaming gross revenue |
| `housing_transaction_value` | MOP million | Residential transaction value |
| `housing_transaction_count` | transactions | Number of residential transactions |
| `*_month_count` | 0–3 | Number of distinct observed months behind each quarterly sum |

### 2.6 Derived shares, indicators and flags (project authors)

| Variable | Unit | Definition |
|---|---|---|
| `gaming_share_service_exports` | 0–1 | `gaming_exports / service_exports` |
| `reexport_share_goods_exports` | 0–1 | `reexports / goods_exports` |
| `covid_2020_2022` | 0 or 1 | 1 from 2020Q1 to 2022Q4 — an analytical period definition, not an official policy calendar |
| `quarter_number` | 1–4 | Calendar quarter extracted from the key |
| `core_complete` | boolean | True when the fields used by the core model are all present |

## 3. Transformation rules

| Rule | How it is applied |
|---|---|
| Quarterly alignment | Official quarterly value preferred; otherwise the sum of three complete monthly observations. A sum is produced only when three **distinct** months are observed; otherwise the quarter is left missing and counted in `*_month_count`. |
| Index handling | Price indices are levels (2011=100); they are never summed across quarters and never averaged into annual figures without an index rebasing. |
| Growth | `100 × Δlog(x)` for strictly positive series; this is the scale of the model outcome and of the scatter panels. |
| Seasonal sensitivity | Quarter effects removed by regressing log changes on Q2–Q4 dummies and keeping the residuals (`Changes minus quarter effects` in Figure 02). |
| AR(1) prewhitening | Each series is filtered with its own estimated AR(1) coefficient before cross-correlation, so that shared autocorrelation cannot manufacture a lead–lag pattern; the estimated phi is reported with a Ljung–Box check. |
| Standardisation | Predictors are standardised inside the scikit-learn `Pipeline` / ridge specifications, never before the train–test split. |
| Chronological validation | The last quarters form a holdout evaluated in time order; cross-validation folds are contiguous blocks, so no future information leaks into training. |

## 4. Missing data and completeness rules

- Quarterly sums require three distinct observed months; a two-month quarter is recorded as
  missing rather than scaled up.
- `core_complete` flags the quarters where every core model field is present; the effective
  sample for the core model is reported with the model output.
- The 2011 residential transaction value differs from the monthly sum by about MOP 3
  million (58,861 vs 58,858). The flag is retained; the notebook does not invent a
  correction, and transaction value is not used as key evidence in the main model.
- 2026Q3 goods trade and 2026Q4 gaming revenue cover fewer than three months at the time of
  extraction; they are documented and excluded from quarterly totals.

## 5. Code map — notebook section to output

| Notebook section | What it computes | Output |
|---|---|---|
| 0 Environment and research settings | Paths, constants, random seed, display settings | — |
| 1 Data import and source limitations | Reads the DSEC workbooks, records SHA-256 hashes | `data/source_manifest.json` |
| 2 Data cleaning and quarterly alignment | `parse_raw`, `complete_quarter_sum`, cross-checks against the handover tables | `outputs/tables/analysis_hpi.csv`, `analysis_price.csv` |
| 2.1 Field-level frequency and source dictionary | 28-field registry with source, vintage and aggregation | `outputs/tables/data_dictionary.csv` |
| 2.2 Download records and remaining source issues | Source catalogue and unresolved-item register | `source_catalogue.csv`, `source_issue_register.csv` |
| 3 EDA and visualisation | Descriptive statistics, grouped means, Figure 01 | `descriptive_statistics.csv`, `annual_summary.csv`, `core_01…` |
| 4 Trends, stationarity, lead–lag | ADF tests, levels-versus-changes comparison, cross-correlations, period split | Figures 02–04, `adf_results.csv`, `cross_correlations.csv` |
| 5 Model development | HAC coefficient estimates, residual and autocorrelation diagnostics | Figure 05, `HAC_association_coefficients.csv` |
| 6 Model evaluation and refinement | Chronological holdout, RMSE against baselines | Figure 06, `temporal_holdout_metrics.csv` |
| 7 Robustness and conclusions | Sensitivity grid, answers to the research question, limitations | `sensitivity_correlations.csv`, `research_conclusions.md` |
| 8 Interactive and course visualisations | Plotly explorer, waffle chart, Folium map, Dash app | `interactive_explorer.html`, `supp_05…`, `macao_location_map.html`, `dashboard_dash.py` |
| 9 References and delivery checks | Hash re-verification, export checks | `outputs/qa_verification.json` |

## 6. Sources and usage

- **DSEC, Macao SAR** — public statistics releases (residential price indices, employment
  earnings, service exports, external merchandise trade, visitor arrivals, gaming revenue,
  housing transactions). Public official statistics; the workbook snapshot supplied for the
  course is redistributed here for reproducibility.
- **World Bank, World Development Indicators** — annual background series (GDP, goods
  exports, goods imports, service exports) in current US dollars. WDI data are published
  under CC BY 4.0.
- No personal, confidential or restricted micro-data are included.

## 7. Known limitations

- 62 quarterly observations: small-sample correlations, especially the 14-quarter recovery
  period, carry wide uncertainty.
- Observational association only; no causal identification.
- Goods trade follows the external merchandise trade definition, service exports follow
  the national-accounts expenditure definition — they are compared by co-movement, never
  summed.
- Some DSEC revision vintages and one indicator ID remain unresolved; they are registered
  in `source_issue_register.csv` rather than silently patched.
- Gaming exports and visitor arrivals are strongly collinear, so they enter separate
  specifications rather than one model.
