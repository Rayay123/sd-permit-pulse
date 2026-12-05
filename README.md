# San Diego Permit Pulse

San Diego Permit Pulse is an end-to-end public-data project that downloads official development approvals, cleans and aggregates the records, fits a transparent monthly baseline forecast, and publishes a browser dashboard.

## Pipeline

1. **Ingest:** download the annual issued-approval CSV files from the City of San Diego Open Data Portal.
2. **Clean:** standardize dates and numbers, remove duplicate approval IDs, and discard invalid processing durations.
3. **Model:** fit a linear trend with annual sine/cosine seasonality and evaluate it on the latest six complete months.
4. **Publish:** write a compact JSON file consumed by the D3 dashboard in `docs/`.
5. **Refresh:** run the pipeline weekly through GitHub Actions.

## Run locally

```bash
pip install -r requirements.txt
sh scripts/download_data.sh
python src/pipeline.py
python -m http.server 8000
```

Then open `http://localhost:8000/docs/`.

## Data source

City of San Diego, Development Services, “Approvals for development projects.” The dataset is updated daily and is available as CSV files from the City’s Open Data Portal.

https://data.sandiego.gov/datasets/development-permits/

## Limitations

Issued permits do not guarantee completed construction. The records include many approval types, and housing-unit fields are not populated for every permit. The forecast is a descriptive baseline and is not an official City projection.

