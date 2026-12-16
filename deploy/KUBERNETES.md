# Kubernetes: EKS, AKS, GKE

```mermaid
flowchart LR
    U[Browser on a private network] -->|Optional internal TLS ingress| W[React web service]
    W -->|Allowlisted same-origin API routes| A[API service]
    A -->|Private link and verified TLS| P[(Shared PostgreSQL)]
    M[Metrics API] -.-> H[Separate web and API HPAs]
    H -.-> W
    H -.-> A
```

The chart targets a **pre-existing** EKS, AKS, or GKE cluster with a network policy implementation and the resource Metrics API. It does not provision a cluster, cloud identity, database, public endpoint, or DNS. Use a dedicated namespace and a private database. Do not expose this no-login synthetic lab to the internet. For private lab access, leave Ingress disabled and port-forward the web service. If using internal Ingress, select an installed compatible controller and validate that its endpoint actually has a private address; an Ingress class name alone does not make a load balancer private.

| Platform | Prerequisites to verify |
|---|---|
| EKS | NetworkPolicy enforcement on workers, Metrics Server, private ingress controller/listener if used, ECR pull access and private RDS PostgreSQL connectivity. |
| AKS | NetworkPolicy-capable networking, Metrics API, private ingress if used, ACR pull access and private Azure Database for PostgreSQL connectivity. |
| GKE | Dataplane V2 or another supported NetworkPolicy implementation, Metrics API, private ingress if used, Artifact Registry pull access and private Cloud SQL connectivity. |

## Deploy to an explicitly selected lab cluster

First apply the app's database schema as a separate migration identity, with a narrowly scoped runtime account. Use the project's documented database URL setting. For managed PostgreSQL, install the CA and verify the PostgreSQL hostname from the API container. Create the namespace and a Secret named `industry-db` with key `url` using your approved secret manager; do not paste credentials into a committed values file. Scan both images and use their immutable registry digests.

```bash
# Set KUBE_CONTEXT, NAMESPACE, WEB_IMAGE and API_IMAGE explicitly first.
helm upgrade --install industry-app deploy/chart --kube-context "$KUBE_CONTEXT" \
  --namespace "$NAMESPACE" --set-string web.image="$WEB_IMAGE" \
  --set-string api.image="$API_IMAGE" --atomic --wait --timeout 15m
kubectl --context "$KUBE_CONTEXT" -n "$NAMESPACE" port-forward svc/web 8080:8080
```

Use an app-specific namespace: Services are named `web` and `api`. The database lives outside the chart. One shared PostgreSQL instance is required when running multiple API replicas; do not use an SQLite file per pod.

## Opt-in 54–108 app pods

Repeat the upgrade with `-f deploy/chart/values-scale.yaml`. The profile configures 27–54 web replicas and 27–54 API replicas (54–108 combined, excluding data services, infrastructure pods and surge). At the upper bound, 10% surge rounds up to six extra pods per deployment, so reserve capacity for **120 app pods** during a concurrent rollout. Metrics Server, node capacity, quotas, pod IPs and DB connection capacity must be available. Use pooled DB connections and validate safe limits before enabling this overlay.

The deployments use readiness checks, zero configured unavailable pods, and a disruption budget. These settings reduce risk but do not guarantee zero downtime. Capture throughput, p95 latency, failed requests and database utilization while rolling and rolling back in a disposable environment. Do not claim capacity from replica counts. Use `helm history` and `helm rollback` for a previously deployed version; Helm will not undo schema or data changes. Keep migrations backward-compatible.

## Defensive controls and boundaries

The API Service is internal and its ingress policy permits only the web workloads in the same release. The pod token is not mounted; containers run non-root with default seccomp and without Linux capabilities. The policy is ingress-only: use provider network controls to restrict DB egress, add real authentication/authorization before wider access, and apply registry, signing, and deployment policies appropriate to the organization.
