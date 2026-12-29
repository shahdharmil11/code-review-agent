# Kubernetes manifests

## Placeholders

| Placeholder | Where | Value |
|---|---|---|
| `${ECR_REGISTRY}` | every service, worker and migration image | ECR registry host |
| `${REDIS_HOST}` | `configmap.yaml` | Redis hostname, without scheme or port |
| `replace-me` | `secret.example.yaml` | your own secret values |
| `IMAGE_PLACEHOLDER` | `evaluate-job.yaml` | full image reference of the evaluation image |

## Secrets

```sh
cp infra/k8s/secret.example.yaml infra/k8s/secret.yaml   # git-ignored
```

Fill in `GITHUB_WEBHOOK_SECRET`, `GITHUB_APP_ID`, `GITHUB_APP_PRIVATE_KEY`,
`OPENAI_API_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `DATABASE_URL`.

## Apply

The ingress needs the AWS Load Balancer Controller, and the autoscaler needs
metrics-server. Images must already be pushed with the `latest` tag.

```sh
export ECR_REGISTRY=<registry-host>
export REDIS_HOST=<redis-hostname>
cd infra/k8s
render() { for f in "$@"; do envsubst '${ECR_REGISTRY} ${REDIS_HOST}' < "$f" | kubectl apply -f -; done; }

# 1. config and secret
render configmap.yaml
kubectl apply -f secret.yaml

# 2. database migration (a finished Job cannot be updated, so remove it first)
kubectl delete job db-migrate --ignore-not-found
render migration-job.yaml
kubectl wait --for=condition=complete job/db-migrate --timeout=300s

# 3. services
render gateway.yaml webhook.yaml orchestrator.yaml reviewer.yaml learner.yaml

# 4. workers
render webhook-worker.yaml learner-worker.yaml

# 5. autoscaling and ingress
render hpa.yaml ingress.yaml
```

`gateway.yaml` also creates a `LoadBalancer` service (`gateway-lb`) next to the ingress.

## Evaluation job

Optional. Set `IMAGE_PLACEHOLDER` to your evaluation image, then run
`kubectl apply -f evaluate-job.yaml`.
