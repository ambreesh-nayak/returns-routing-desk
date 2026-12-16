#!/usr/bin/env python3
"""Produce reviewed Argo CD resources; never contacts GitHub or Kubernetes."""
import argparse
import json
import re

APP = "returns-routing-desk"
REPO = f"https://github.com/ambreesh-nayak/{APP}.git"
SYSTEM_NAMESPACES = {"default", "argocd", "kube-system", "kube-public", "kube-node-lease"}


def render(revision, web, api, namespace, profile, controller_namespace):
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or revision == "0" * 40:
        raise ValueError("Use the full reviewed Git commit SHA.")
    for image in (web, api):
        if not re.fullmatch(r"[a-zA-Z0-9_./:-]+@sha256:[0-9a-f]{64}", image):
            raise ValueError("Use fully qualified approved image digests, not tags.")
        if "/" not in image.split("@", 1)[0]:
            raise ValueError("Use explicit registry and repository names.")
    for value in (namespace, controller_namespace):
        if not re.fullmatch(r"[a-z0-9](?:[-a-z0-9]{0,61}[a-z0-9])?", value):
            raise ValueError("Invalid Kubernetes namespace.")
    if namespace in SYSTEM_NAMESPACES or namespace == controller_namespace:
        raise ValueError("Choose a dedicated non-system workload namespace.")
    if profile not in ("lab", "scale"):
        raise ValueError("Use lab or scale.")
    server = "https://kubernetes.default.svc"
    meta = {"name": APP, "namespace": controller_namespace}
    dest = {"server": server, "namespace": namespace}
    chart = {
        "repoURL": REPO, "targetRevision": revision, "path": "deploy/chart",
        "helm": {"releaseName": APP, "parameters": [
            {"name": "web.image", "value": web, "forceString": True},
            {"name": "api.image", "value": api, "forceString": True},
        ]},
    }
    if profile == "scale":
        chart["helm"]["valueFiles"] = ["values-scale.yaml"]
    allow = [
        ("", "Service"), ("apps", "Deployment"), ("autoscaling", "HorizontalPodAutoscaler"),
        ("policy", "PodDisruptionBudget"), ("networking.k8s.io", "NetworkPolicy"),
    ]
    return {"apiVersion": "v1", "kind": "List", "items": [
        {"apiVersion": "argoproj.io/v1alpha1", "kind": "AppProject", "metadata": meta,
         "spec": {"description": "One repository and one dedicated namespace; no cluster-scoped resources.",
                  "sourceRepos": [REPO], "destinations": [dest], "clusterResourceWhitelist": [],
                  "namespaceResourceWhitelist": [{"group": group, "kind": kind} for group, kind in allow]}},
        {"apiVersion": "argoproj.io/v1alpha1", "kind": "Application", "metadata": meta,
         "spec": {"project": APP, "destination": dest, "source": chart,
                  "syncPolicy": {}}},
    ]}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--revision", required=True)
    p.add_argument("--web-image", required=True)
    p.add_argument("--api-image", required=True)
    p.add_argument("--namespace", default=APP)
    p.add_argument("--profile", choices=("lab", "scale"), default="lab")
    p.add_argument("--controller-namespace", default="argocd")
    args = p.parse_args()
    try:
        result = render(args.revision, args.web_image, args.api_image,
                        args.namespace, args.profile, args.controller_namespace)
    except ValueError as exc:
        p.error(str(exc))
    print(json.dumps(result, indent=2))
