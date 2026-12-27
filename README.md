# Zippto Night Owl
Are late-night grocery delivery orders making or losing money? **Losing: about Rs 6.32 lakh of contribution margin from 28 Sep to 22 Nov 2026.** Recommendation: Restrict (see `reports/cfo_memo.pdf`).

## Run
    pip install -r requirements.txt
    # unzip the official dataset into data/raw/
    python run_pipeline.py
    streamlit run app.py

## Layout
`src/` cleaning, analysis, experiment, memo · `sql/` the 12 queries · `reports/` answers, quality, economics, experiment, memo · `data/processed/` app data (raw data is not committed)

## Assumptions
IST night is 00:00–04:00. Net revenue follows `cost_sheet.json`. CM excludes refunds; after-refund figures are shown separately. Store cost covers 16 night stores for every night from 28 Sep.

## Deploy (Streamlit Community Cloud)
Push to GitHub, open share.streamlit.io, choose Create app, select the repo, branch `main`, file `app.py`, and deploy.

## Screenshots
![Executive](screenshots/1_executive.png)
![Experiment](screenshots/5_experiment.png)
