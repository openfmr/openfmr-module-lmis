# OpenFMR Module: Logistics Management Information System (LMIS)

The **LMIS module** is the local facility's source of truth for supply chain inventory within the [OpenFMR](https://github.com/openfmr) Health Information Exchange. It manages **SupplyDelivery**, **SupplyRequest**, and **InventoryReport** FHIR R4 resources via a dedicated HAPI FHIR server and includes a **Sync Worker** that reconciles data with a Central Master LMIS when internet connectivity is available.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                  openfmr_global_net                      │
│                                                         │
│  ┌──────────────┐    ┌───────────────────┐              │
│  │ lmis-postgres│◄───│ lmis-fhir-server  │◄──┐         │
│  │  (postgres:15)│    │ (hapiproject/hapi) │   │         │
│  └──────────────┘    └───────────────────┘   │         │
│                                               │         │
│  ┌──────────────────┐  ┌─────────────────┐   │         │
│  │lmis-staging-     │◄─│ lmis-sync-worker│───┘         │
│  │postgres          │  │   (FastAPI)     │              │
│  └──────────────────┘  └────────┬────────┘              │
│                                 │                       │
└─────────────────────────────────┼───────────────────────┘
                                  │  POST /sync/supply
                                  ▼
                      ┌───────────────────────┐
                      │  Central Master LMIS  │
                      │  (pushes webhooks)    │
                      └───────────────────────┘
```

## Services

| Service | Image | Purpose |
|---|---|---|
| `lmis-postgres` | `postgres:15` | Database backend for the HAPI FHIR server |
| `lmis-fhir-server` | `hapiproject/hapi:latest` | Local FHIR R4 inventory registry (port 8086→8080) |
| `lmis-staging-postgres` | `postgres:15` | Quarantine DB for supply chain data conflicts |
| `lmis-sync-worker` | Built from `./sync-worker` | FastAPI webhook receiver (port 8087→8000) |

## Quick Start

### Prerequisites
- Docker & Docker Compose
- The `openfmr_global_net` network must exist (created by `openfmr-core`):
  ```bash
  docker network create openfmr_global_net
  ```

### Run
```bash
cp .env.example .env
# Edit .env with production credentials
docker compose up -d
```

### Verify
```bash
# HAPI FHIR server
curl http://localhost:8086/fhir/metadata | jq '.fhirVersion'

# Sync Worker health
curl http://localhost:8087/health
```

## Sync Workflow

The `POST /sync/supply` endpoint implements the following logic:

1. **Validate** — Ensure `resourceType` is `SupplyDelivery`, `SupplyRequest`, or `InventoryReport`.
2. **Extract Identifier** — Pull the primary tracking identifier (e.g., National Batch Number, Central Dispatch ID) from the `identifier` array.
3. **Search Local** — Query the local HAPI FHIR server for an existing resource with that identifier.
4. **No Match → Create** — Forward the payload to the local FHIR server (e.g., a new delivery from the central warehouse).
5. **Match Found → Compare** — If the local facility has modified the record (e.g., marked a `SupplyRequest` as fulfilled, adjusted an `InventoryReport` count), quarantine both versions in `lmis-staging-postgres` for manual Data Steward review. If identical, skip (idempotent).

## File Structure

```
openfmr-module-lmis/
├── docker-compose.yml          # 4-service stack on openfmr_global_net
├── .env.example                # Environment variable template
├── README.md                   # This file
├── config/
│   └── hapi-application.yaml   # HAPI FHIR Spring Boot configuration
└── sync-worker/
    ├── Dockerfile              # Python 3.12-slim + Uvicorn
    ├── requirements.txt        # fastapi, uvicorn, httpx, asyncpg, pydantic
    └── app/
        ├── main.py             # FastAPI app with POST /sync/supply
        ├── fhir_client.py      # Async HAPI FHIR HTTP client (httpx)
        ├── staging_db.py       # Async staging DB client (asyncpg)
        └── models.py           # Pydantic models for payloads & conflicts
```

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `LMIS_FHIR_DB_NAME` | `lmis_hapi` | HAPI FHIR database name |
| `LMIS_FHIR_DB_USER` | `lmis_admin` | HAPI FHIR database user |
| `LMIS_FHIR_DB_PASSWORD` | `lmis_secret` | HAPI FHIR database password |
| `LMIS_STAGING_DB_NAME` | `lmis_staging` | Staging database name |
| `LMIS_STAGING_DB_USER` | `staging_admin` | Staging database user |
| `LMIS_STAGING_DB_PASSWORD` | `staging_secret` | Staging database password |
| `LOCAL_FHIR_URL` | `http://lmis-fhir-server:8080/fhir` | Local FHIR server base URL |

## License

Part of the OpenFMR project.
