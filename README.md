# Rossmann Store Sales Analytics & Forecasting

An end-to-end retail analytics project using Python, SQL, machine learning, and Power BI. It analyzes daily sales across Rossmann stores and compares forecast models with a previous-week baseline.

## Latest refreshed release

[Download the Rossmann model refresh pack](https://github.com/UtsavThakur0208/Rossmann-Sales-Forecasting-and-Analytics/releases/tag/rossmann-model-refresh-2026-12). It includes the trained XGBoost model, model comparison metrics, feature importance, holdout predictions, and the model evaluation PDF.

## Project highlights

- Clean and join the Kaggle sales and store files.
- Explore sales, customer, promotion, holiday, and store patterns.
- Run SQL business analysis.
- Compare regression models with a same-store, same-weekday baseline.
- Explore results in a multi-page Power BI dashboard.

## Repository structure

```text
Rossmann-Sales-Forecasting-and-Analytics/
├── DashBoard/
│   ├── RossMann DashBoard.pbix
│   ├── RossMann DashBoard.pdf
│   ├── Rossmann_Model_Evaluation.pdf
│   └── ScreenShots/
├── Data/
│   ├── Raw/                       # train.csv downloaded; store.csv included
│   └── Processed/                 # Created by the cleaning notebook
├── Model/
│   ├── rossmann_sales_forecasting.pkl
│   ├── model_performance.csv      # Model and baseline scores
│   ├── feature_importance.csv     # XGBoost feature importance
│   └── test_predictions.csv       # Holdout predictions and residuals
├── NoteBooks/
│   ├── 01_Data_Cleaning.ipynb
│   ├── 02_Exploratory_Data_Analysis.ipynb
│   ├── 03_SQL_Business_Analysis.ipynb
│   └── 04_Machine_Learning_Sales_Forecasting.ipynb
├── requirements.txt
└── README.md
```

## Dataset

The Kaggle training file `train.csv` is not included. The repository includes `Data/Raw/store.csv`. Download `train.csv` from the [Rossmann Store Sales competition](https://www.kaggle.com/competitions/rossmann-store-sales) and place it here:

```text
Data/Raw/train.csv
Data/Raw/store.csv
```

The test competition file is not required for this historical holdout evaluation. The notebook assumes `Open`, promotions, calendar, holiday, and store attributes are known when each daily forecast is issued.

## Run from the repository root

```bash
pip install -r requirements.txt
jupyter notebook
```

Run the notebooks in order. The cleaning notebook creates `Data/Processed/cleaned_sales.csv`; the EDA, SQL, and forecasting notebooks read that file. The forecasting notebook writes the selected model, performance table, feature importance, and holdout predictions under `Model/`.

Open the dashboard in Power BI Desktop at `DashBoard/RossMann DashBoard.pbix`. The PBIX and `DashBoard/RossMann DashBoard.pdf` are older snapshots. `DashBoard/Rossmann_Model_Evaluation.pdf` contains the refreshed model evaluation; it is not a Power BI dashboard export. Use the CSV files in the release pack to refresh the PBIX in Power BI Desktop.

## Explore forecasting errors without Power BI

Open [Forecast Review](DashBoard/Forecast_Review.html) locally after generating it:

```bash
python tools/build_forecast_review.py
```

The standalone report shows the published baseline comparison, then ranks stores by average absolute error for any selected month, with a minimum sample filter. It uses the committed holdout predictions. Store and month views use every exported open day, while the published comparison uses only rows with available previous-week sales. The report does not retrain the model or refresh the PBIX.

## Forecast evaluation

The model was rerun on the full training dataset (1,017,209 rows). Dates through **2015-01-23** were used for training; **2015-01-24 through 2015-07-31** were held out by whole calendar date.

| Model | MAE | RMSE | R² | Open-day MAE |
|---|---:|---:|---:|---:|
| XGBoost | 846.52 | 1244.38 | 0.8960 | **965.36** |
| Decision Tree | 852.20 | 1389.69 | 0.8703 | 1025.72 |
| Random Forest | 1267.39 | 1914.65 | 0.7538 | 1525.46 |
| Linear Regression | 1703.62 | 2451.44 | 0.5964 | 1942.60 |
| Previous-week same-weekday baseline | 2097.19 | 3154.73 | 0.3316 | 2248.32 |

The notebook selects the ML model by the lowest open-day MAE. XGBoost's open-day MAE is about **57% lower** than the previous-week baseline on this holdout. The baseline assumes a daily rolling forecast with the previous week's actual sales available. The evaluation also assumes `Open`, promotions, holidays, calendar features, and store attributes are known when each forecast is issued; same-day `Customers` is excluded.

The selected XGBoost model is saved compressed as `Model/rossmann_sales_forecasting.pkl`. The metric table, feature importance, and holdout predictions are in `Model/model_performance.csv`, `Model/feature_importance.csv`, and `Model/test_predictions.csv`. The refreshed model evaluation is in `DashBoard/Rossmann_Model_Evaluation.pdf`; the Power BI PBIX and its exported PDF still need a refresh in Power BI Desktop.

## Tools

Python, Pandas, NumPy, scikit-learn, XGBoost, SQL, Jupyter, Power BI, and DAX.
