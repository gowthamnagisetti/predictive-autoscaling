# Predictive autoscaling on Kubernetes

How early should a service add replicas when traffic starts climbing? This lab compares scaling on observed requests with a 30-second forecast. Run the simulation with Python alone or deploy a small HTTP service on Minikube.

```mermaid
flowchart TD
  L[Traffic generator] --> W[HTTP pods]
  W -->|Request counters| P[Prometheus]
  P -->|10 second samples| F[Forecast exporter]
  F -->|Forecast RPS| P
  P -->|Higher of observed and predicted demand| K[KEDA]
  K --> H[Horizontal Pod Autoscaler]
  H -->|Replica count| W
  P --> G[Grafana]
```

## Reproduce the simulation

Use Python 3.10 or later from this directory.

```sh
python -m unittest -v
python compare.py
```

| Policy | Estimated unserved requests | Unused request capacity |
| --- | ---: | ---: |
| Observed traffic | 3,403 | 12,475 |
| Observed traffic plus trend | 238 | 15,410 |

The trend policy traded 2,935 additional unused request slots for 3,165 fewer missed requests. Both policies see the same smooth synthetic wave, 10 requests/second per pod and a fixed 30-second delay over 180 ten-second intervals. The simulator ignores queues, HPA tolerance, stabilization and scheduling jitter. These figures describe the simulation only. Neither the Transformer nor a live cluster produced them.

## Run on Minikube

Use a local Minikube profile with Docker builds, kubectl, Helm and KEDA 2.x. Check the current context before creating resources. If KEDA is absent, install it once on a disposable cluster with Helm.

```sh
minikube start
kubectl config current-context
helm repo add kedacore https://kedacore.github.io/charts
helm repo update
helm upgrade --install keda kedacore/keda -n keda --create-namespace --wait
minikube image build -t scale-demo:v1 .
kubectl create namespace scale-demo
kubectl -n scale-demo apply -f deploy.yaml
kubectl -n scale-demo get pods,scaledobject,hpa
kubectl -n scale-demo port-forward svc/prometheus 9090:9090
```

Open [Targets](http://localhost:9090/targets) on your computer. Expect one forecast target and one workload target per ready pod. Allow about 90 seconds for warm-up. In another terminal run

```sh
kubectl -n scale-demo run traffic --restart=Never --image=scale-demo:v1 --image-pull-policy=Never --command -- python load.py
kubectl -n scale-demo get hpa -w
```

Inspect logs with `kubectl -n scale-demo logs traffic`. Delete the completed traffic pod before repeating. In Grafana import dashboard.json and select a Prometheus data source reachable from the Grafana server. For in-cluster Grafana use `http://prometheus.scale-demo.svc.cluster.local:9090`.

## How the connection works

Pods use Service DNS. Only the browser uses localhost through port forwarding. A headless Service exposes each pod IP so Prometheus can track independent counters. Rate is computed per pod before summing. The exporter queries the last ten minutes, fits a slope to six samples and caps the forecast at twice current demand. After 25 seconds without a successful prediction it omits the forecast. KEDA can then use observed traffic. Losing Prometheus itself breaks both signals.

If the graph is empty, check `kubectl -n scale-demo get endpointslices`, query `up` in Prometheus, then inspect `kubectl -n scale-demo logs deploy/forecast`. The manifests assume the cluster.local DNS suffix. For a reactive control run, scale the forecast deployment to zero, wait for its target to go down and repeat the load after replicas settle.

## Optional Transformer

Build on a Docker-backed Minikube profile in a Bash shell. The build trains a small CPU encoder on synthetic sine waves with a 12-sample context. Its output replaces the trend signal. Evaluate it separately on representative traffic before relying on it.

```sh
docker build --target transformer -t scale-demo:ml .
docker run --rm --entrypoint python scale-demo:ml compare.py --transformer
minikube image load scale-demo:ml
kubectl -n scale-demo set image deployment/forecast app=scale-demo:ml
kubectl -n scale-demo logs deploy/forecast
```

Restore the baseline with `kubectl -n scale-demo set image deployment/forecast app=scale-demo:v1`. Remove only the dedicated lab namespace with `kubectl delete namespace scale-demo`. KEDA remains installed.

This is a local lab with ephemeral metrics. AWS ingestion and production authentication are outside this build.
