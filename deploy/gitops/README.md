# Argo CD delivery

A GitHub push **does not deploy**. Build and scan the images in CI, publish approved digests to your registry, and record those digests together with the reviewed source SHA in a restricted environment repository or promotion record. Argo CD then renders the same Helm chart and shows a diff for an authorized operator to approve manually.

```bash
# Existing cluster, Argo CD and dedicated namespace. Provision DB and Secret outside Argo.
python3 deploy/gitops/render.py --revision "$GIT_SHA" \
  --web-image "$WEB_IMAGE" --api-image "$API_IMAGE" > application.json
# Review both resources before registering them with Argo CD:
kubectl --context "$KUBE_CONTEXT" apply -f application.json
argocd app diff returns-routing-desk
# Run only after the reviewed diff and on an approved lab cluster:
argocd app sync returns-routing-desk
```

Use `--profile scale` only after capacity testing. Use `--namespace` to choose an existing dedicated workload namespace. The generated AppProject permits only this Git repository and this namespace on the controller's cluster, no cluster-scoped resources, and no Secrets. It intentionally does not permit Ingress; use port-forwarding for the lab or have the platform administrator review any separate ingress and its controls. No auto-sync, auto-prune, or cascade-delete finalizer is enabled.

For a rollback, restore the last approved Git SHA **and both image digests**, preview the diff, and sync manually. A rollback does not undo database mutations; use compatible migrations. To avoid competing changes, do not manage the same workloads simultaneously via a separate Helm release.

References: [Argo CD Application spec](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/) and [AppProject restrictions](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).
