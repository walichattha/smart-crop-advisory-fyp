# Smart Crop Advisory - Pakistan dataset (state on 20 Dec 2026)
Run every script from this pk/ folder.

data/processed/
00_district_master.csv          131 districts, lat/lon for 130 (HDX/OCHA COD-AB 2022; Sub-Division Hassan Khel blank)
01_crop_statistics_pakistan.csv 1,292 rows: 131 districts x 5 crops x 2022-23 / 2023-24 (MNFSR tables)
01_validation_report.txt        district sums checked against provincial + national totals
02_soil_properties.csv          130 districts, SoilGrids 0-30 cm (6 needed a point ~5.6 km from centre, written in notes). No P or K.
03_weather_history.csv          Open-Meteo daily, 130 districts, 2022-01-01 to 2025-03-31 (154,180 rows) - kept on the laptop only (12.6 MB)
03b_ndvi_monthly.csv            MODIS monthly NDVI, 130 districts, Jan 2022 - Feb 2025, cropland pixels in a 15 km circle (ml/ndvi_gee.js)
04_seed_varieties.csv           255 Punjab varieties (see GAPS_AND_NOTES_seed_calendar.txt)
05_crop_calendar.csv            PMD calendars, Punjab / Sindh / KP / Balochistan
07_ml_training_table.csv        district x crop x year with season weather, season NDVI, soil and the proxy suitability label
per_crop_results.csv            grouped-by-district cross-validation results, one model per crop
08_dataset_sources.csv          where every file came from

Order: fetch_weather.py -> fetch_soil.py (-> fetch_soil_retry.py for empty points) -> build_training_table.py -> train_per_crop.py
train_baseline.py is the older single pooled model; train_per_crop.py is the one whose results go on the slides.
Rebuild 01: python ml/build_crop_stats_pakistan.py (reads data/raw/mnfsr_2023_24_part*.txt)
