# Security and testing scope

This is an unauthenticated, local-first training app. Use synthetic records only. Do not put real customer, shipment, patient, payment, credential, or production data into it. Public source does not mean public runtime access.

- The browser reaches a fixed API upstream through the web tier. The cluster API Service is internal; NetworkPolicy allows ingress from the matching web deployment only where enforced.
- Workload pods are non-root, drop Linux capabilities, disable privilege escalation and token mounting, use default seccomp, and have read-only roots with bounded temporary space.
- Database credentials come from an externally provisioned Secret. Use separate migration and runtime roles, verified TLS, restricted egress and encrypted backups on hosted PostgreSQL. Never commit a Secret manifest or Kubernetes configuration with real credentials.
- GitHub Actions runs application checks plus a Trivy source secret scan, chart configuration scans for both profiles and image vulnerability scans. The security workflow has read-only repository permissions and does not publish images or deploy. A blocked gate needs a reviewed fix, not a lowered threshold.
- No real IAM, cloud control, clinical, payment or security response operations are performed. Before wider use add identity, authorization, quotas, audit logging, and test a realistic rollout with synthetic traffic.

Report a security finding privately to the repository owner. Do not paste credentials or live business data into issues.
