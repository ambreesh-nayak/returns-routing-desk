# Returns Routing Desk

Route synthetic returns by product class, tamper state and sale age. Decisions are recorded but never issue refunds.

## Three tiers

```text
React UI / NGINX :8080 → internal Python API :8081 → SQLite (local) or PostgreSQL (shared)
```

Only the API accesses SQL. A transaction serializes decision reads and writes across clients, preventing duplicate reservations and conflicting state transitions in this bounded lab. Up to 500 synthetic records are allowed; at capacity it refuses new writes. The coarse database lock is deliberate for correctness, not a capacity benchmark.

## Run and test locally

Use Node 24, npm and Python 3.12+. No cloud account is needed.

```sh
npm --prefix web ci --ignore-scripts
npm --prefix web run build
python3 -m unittest discover -s tests -v
python3 api.py # terminal 1
python3 web.py # terminal 2
```

Open http://127.0.0.1:8080. Compare a sealed general return with a damaged battery return. Submit the same return ID again to confirm duplicate protection.

The tests exercise real HTTP traffic through the web and API tiers against a temporary SQLite file and check restart persistence. They are not tests of a real Kubernetes rollout or cloud PostgreSQL availability.

## Kubernetes contract

Build the UI with context `web/` and `web/Dockerfile`; build the API with context `.` and `api.Dockerfile`. The NGINX image routes only `/api/config` and `/api/records` to the same-namespace Service named `api` on port 8081. UI health: `/healthz`; API health: `/health` including a basic database schema check. The locked-down API container uses `LAB_DATABASE_URL` from a Kubernetes Secret. Use a **private** PostgreSQL endpoint; require TLS in the connection string (prefer `sslmode=verify-full` with the cloud CA). Apply `db/schema.sql` with a separate migration principal before running the app. Use one isolated database per lab. Grant the runtime role CONNECT to the database, USAGE on the schema, SELECT / INSERT on `evidence`, and USAGE on its identity sequence. The PostgreSQL advisory lock is transaction-scoped; the runtime role needs no UPDATE or DELETE privileges. All writes must pass through the API.

Expose only the presentation tier. Deny API ingress except from the presentation tier and prevent direct access to the Postgres port; install a CNI enforcing NetworkPolicy. The containers are lab defaults, not production web servers or security boundaries. Add real user authorization, ingress throttling, monitored pooling and load tests before public or high-scale use. Never enter real shipment, customer, stock or payment data.

No infrastructure is provisioned or deployed by this repository.

## Cloud architecture and DevSecOps

[Portable Kubernetes profile and architecture](deploy/KUBERNETES.md) · [Security controls and limitations](SECURITY.md) · [Argo CD GitOps](deploy/gitops/)

The opt-in Helm profile configures **54–108 application pods** across web and API. A shared PostgreSQL service is outside the chart. These are configured limits, not measured throughput; managed database and cloud rollout are not verified. The default profile is intentionally small and private.

## Public design references

- [Amazon Builders’ Library: retry-safe APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) informed how to think about duplicate operations; this is not Amazon code or architecture.
- [Eternal/Blinkit company overview](https://b.zmtcdn.com/investor-relations/Eternal_Ltd_Company_overview_April_2025.pdf#page=14), [Zepto public filing](https://investors.zepto.com/documents/Zepto%20Limited%20-%20UDRHP-I.pdf#page=150), and [Flipkart Minutes fulfilment overview](https://stories.flipkart.com/announcement/flipkart-minutes-crosses-1-000-micro-fulfilment-centers-in-under-two-years) supplied public quick-commerce context. The app rules and demo data are independently created.
