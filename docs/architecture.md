# System Architecture — Manufacturing Data Intelligence ETL Pipeline

## 1. Architectural Overview

This project implements a modular, contract-driven **ETL (Extract, Transform, Load)** pipeline designed to ingest manufacturing operating records, enforce strict data quality controls, persist structured datasets into **SQLite**, and produce deterministic production metrics in both console and JSON formats.

The architecture follows **Separation of Concerns**, isolating ingestion/validation, analytics, persistence, and CLI orchestration into independent Python modules so each layer can be tested and evolved without side effects.

---

## 2. End-to-End Data Flow

```text
                    ┌────────────────────────────────────────┐
                    │  contracts/production_contract.yaml    │
                    │  (Schema, Regex, Severities, Rules)    │
                    └───────────────────┬────────────────────┘
                                        │ governs
                                        ▼
┌─────────────────────┐    ┌──────────────────────────┐    ┌──────────────────────────┐
│ data/SampleData1.csv│───►│   src/processing.py      │───►│    src/analytics.py      │
│  (2,500 raw rows)   │    │  1. Extract (CSV read)   │    │  Calculate 5 required    │
└─────────────────────┘    │  2. Safe coercion        │    │  metrics + error/alert   │
                           │  3. Split:               │    │  summaries               │
                           │     • df_clean (2,484)   │    └────────────┬─────────────┘
                           │     • df_errors (16)     │                 │
                           └────────────┬─────────────┘                 ▼
                                        │                  ┌──────────────────────────┐
                                        └─────────────────►│     src/storage.py       │
                                                           │  • output/production.db  │
                                                           │  • output/results.json   │
                                                           └──────────────────────────┘
                                                                        ▲
                                                           ┌────────────┴─────────────┐
                                                           │       src/main.py        │
                                                           │   CLI & Orchestration    │
                                                           └──────────────────────────┘