# k3s Demo Deployment

These manifests target a single-node demonstration cluster with an nginx ingress controller and
cert-manager already installed.

1. Publish tagged backend and frontend images using the GitHub Actions workflow.
2. Replace `REPLACE_OWNER`, `REPLACE_TAG`, and `ledger.example.com` in `blackbox-ledger.yaml`.
3. Copy `secret.example.yaml` to an untracked secret manifest, populate all secrets, and generate
   the basic-auth `auth` value with `htpasswd`.
4. Create the namespace, apply secrets, then apply the workloads:

```bash
kubectl create namespace blackbox-ledger --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f /secure/path/blackbox-secrets.yaml
kubectl apply -f k8s/blackbox-ledger.yaml
kubectl -n blackbox-ledger wait --for=condition=complete job/blackbox-migrate --timeout=120s
kubectl -n blackbox-ledger rollout status deployment/backend
kubectl -n blackbox-ledger rollout status deployment/frontend
kubectl -n blackbox-ledger rollout status deployment/worker
```

For each deployment release, create a new migration Job name or delete the completed old Job
before applying the updated manifest. The public ingress is protected with basic authentication
and a conservative request rate limit to preserve OpenRouter free-plan capacity.
