# 03 – Day-ahead load forecasting for Austria: baselines vs LightGBM (transformers in progress)

**Question:** how much better than simple baselines can day-ahead load forecasts for Austria be, and do transformer-based and pretrained foundation models add value on top of gradient boosting?

## Data
- APG *Actual total load*, 15-minute values for the APG control area, downloaded from the APG market transparency page (contact for licence questions: marktinformation@apg.at). Public data, credited to APG.
- File coverage: 2009–2022. 2009 is empty, 2010–2011 cover fewer grid areas, so the study uses **2012–2022** (hourly means).
- Cleaning: local-time files with daylight-saving markers (2A/2B) converted to UTC; **5 metering-fault windows** (load drops to 100–2800 MW for 9–26 h in 2014–2015) masked as missing; no further outlier removal.

## Setting (no leakage)
Forecast issued on day D-1 at 10:00 local time for all 24 hours of day D. Features use only data before the cutoff: same hour 2/7/14 days earlier, mean of the same hour over 4 weeks, load level of the morning of D-1, calendar (hour, weekday, season) and Austrian public holidays.

## Evaluation
- Validation 2019 (train 2012–2018) to choose the number of trees; **test 2020, 2021, 2022** with yearly re-training (train on all earlier years). 2020 is the COVID shock, 2022 the energy crisis.
- Metrics: MAE, RMSE, MAPE on hourly values.

## Results so far (test 2020–2022)
| Model | MAE (MW) | RMSE (MW) | MAPE |
|---|---|---|---|
| Naive: same hour last week | 367 | 560 | 5.2 % |
| Naive: mean of last 4 weeks | 407 | 566 | 5.8 % |
| LightGBM | 203 | 282 | 2.9 % |

LightGBM reduces MAE by about 45 % against the best naive baseline in each test year (2020: 197 vs 349, 2021: 210 vs 379, 2022: 202 vs 374 MW). The two most important features are the 4-week mean and last week's value, so most of the gain comes from combining history with calendar and morning-level information.

## Not yet done
- Transformer trained on the data (PatchTST) and a pretrained foundation model (Chronos / TimesFM), zero-shot. These need a GPU and downloads from Hugging Face, so they run on Kaggle/Colab.
- Comparison with the operator's published day-ahead forecast (ENTSO-E; the APG archive contains actual load only).
- Weather (temperature) as an extra input, and a significance test (Diebold-Mariano).

## Limits
- No weather data in this version; no published-forecast benchmark yet.
- APG archive ends in 2022, so the most recent years are not tested.
- The 2016 level shift (+≈400 MW in the annual mean) is not explained by APG; yearly re-training absorbs it but it is not investigated.

## Run
```
pip install lightgbm scikit-learn holidays pandas matplotlib
python src/prepare.py <folder with APG English CSVs> data/apg_hourly_2012_2022.csv
python src/forecast_classic.py
python src/plots_classic.py
```
