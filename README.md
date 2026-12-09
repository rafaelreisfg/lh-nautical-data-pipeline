# LH Nautical — Data Engineering, Analytics & Machine Learning Pipeline

End-to-end Data Engineering, SQL Analytics, and Data Science project built on **LH Nautical's** transactional ecosystem. The pipeline covers automated PostgreSQL schema inference, idempotent raw data ingestion, business intelligence queries, time-series demand forecasting, and an item-item collaborative filtering recommender system.

## Project Architecture

```text
lh-nautical-data-pipeline/
├── .env.example                 # Environment variables template for PostgreSQL
├── .gitignore                   # Git ignore rules (virtual envs, secrets, raw CSVs)
├── requirements.txt             # Python dependencies
├── README.md                    # Technical and executive documentation
├── data/                        # Input directory for raw CSV files
├── sql/
│   ├── ddl/
│   │   └── schema.sql           # Auto-generated PostgreSQL DDL from CSV files
│   └── analytics/
│       ├── elite_clients.sql
│       └── calendar_dimension.sql
└── src/
    ├── config.py                # Global constants and shared business rules
    ├── etl/
    │   ├── generate_schema.py   # Type inference and PostgreSQL DDL generator
    │   └── load_data.py         # Idempotent bulk ingestion via native COPY
    └── models/
        ├── data_loader.py       # Shared data loading and cleaning layer
        ├── demand_forecast.py   # Demand forecasting (3-Month Moving Average)
        └── recommender.py       # Item-item collaborative filtering (Cosine Similarity)
