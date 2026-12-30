# Self-Healing Kubernetes Monitor

A single-cluster service that receives Prometheus alerts, inspects the affected
Kubernetes workload, performs a configured recovery action, and records the result
in SQLite. It includes a Flask dashboard, a Prometheus and Alertmanager setup, and
a local Minikube workflow for development.

[![CI](https://github.com/Tuhin-SnapD/Self-Healing-Kubernetes-Monitor/actions/workflows/central-ci.yml/badge.svg)](https://github.com/Tuhin-SnapD/Self-Healing-Kubernetes-Monitor/actions/workflows/central-ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](requirements.txt)
[![Status](https://img.shields.io/badge/status-single--cluster-orange.svg)](#configuration)

> **Status:** single-cluster and alert-driven. Alertmanager posts a Prometheus alert to this service, which inspects the affected workload through the Kubernetes API, performs a configured action (restart pods, scale a deployment, roll back a rollout), and records the outcome in SQLite. The dashboard reads live inventory from the cluster; healing history comes from recorded actions. There is no multi-cluster routing.

## Screenshots

The operator view brings live Kubernetes pod health, deployment readiness, container
restarts, healing readiness, action outcomes, and recovery history into one responsive
dashboard. Live inventory is read from the Kubernetes API; healing history remains
the actual actions recorded by the monitor.

### Dashboard

![Self-Healing Kubernetes Monitor dashboard](screenshots/dashboard-overview.png)

### Mobile dashboard

The layout adapts for smaller screens, with stacked live inventory cards and a labeled
pod and healing activity view.

![Self-Healing Kubernetes Monitor mobile dashboard](screenshots/dashboard-mobile.png)

### Prometheus target health

![Prometheus scrape targets and health](screenshots/prometheus-targets.png)

## Features

- Alertmanager webhook receiver for firing alerts.
- Kubernetes operations for restarting pods, scaling deployments, and rolling back
  to a prior ReplicaSet revision.
- Prometheus rules for pod restarts, pod readiness, and deployment replica health.
- SQLite action history and statistics API.
- Live pod, deployment, namespace, node, readiness, and restart inventory from the
  Kubernetes API.
- Readiness and liveness endpoints suitable for Kubernetes probes.
- Local dashboard mode when Kubernetes is not configured. Healing remains disabled
  until the service can reach a cluster.

## Dashboard data

The overview keeps **live cluster state** separate from **recorded healing activity**:

- The inventory is read from the Kubernetes API when the dashboard is rendered. It
  reports pod count, ready pods, pods needing attention, deployment readiness, active
  namespaces, nodes hosting pods, and current container restart counters.
- Pod readiness means the pod is in the `Running` phase and all regular containers
  report ready. `Pending`, `Failed`, `Unknown`, `Terminating`, and running-but-not-ready
  pods are counted as needing attention. Completed (`Succeeded`) pods are not treated
  as failures.
- The pod table shows up to 10 pods. Pods needing attention appear first, followed by
  pods with the highest restart count. The summary counts still include the full
  cluster inventory.
- Inventory reads are read-only. They use the service account's existing permissions
  to list pods and namespaces and read deployments; they do not create alerts or
  change workloads.
- Healing totals and the recent-action table come from real webhook attempts persisted
  in SQLite. The dashboard does not add sample healing records. Its automatic refresh
  runs every 30 seconds, while the API snapshot is recalculated on each request.

If Kubernetes credentials or the API are unavailable, the inventory is omitted and
the dashboard continues to show the available healing history. In `/api/stats`, the
`cluster` property is `null` in that case.

## Architecture

```mermaid
flowchart LR
    KSM[kube-state-metrics] --> P[Prometheus]
    P --> A[Alertmanager]
    A -->|POST /webhook| M[Monitor API]
    M --> H[Healing handler]
    H --> K[Kubernetes API]
    H --> D[(SQLite history)]
    D --> UI[Dashboard and JSON API]
    P --> G[Grafana]
```

## Quick start with Minikube

### Requirements

- Windows, macOS, or Linux.
- Docker Desktop or another supported Minikube driver.
- Minikube and `kubectl`.
- Python 3.11 or newer for local development and the test suite.

For installation help, see the [Minikube start guide](https://minikube.sigs.k8s.io/docs/start/).

### 1. Start a local cluster

From the repository root:

```powershell
minikube start --profile=self-healing --driver=docker --cpus=2 --memory=4096
kubectl config use-context self-healing
kubectl get nodes
```

The cluster profile is named `self-healing`. Starting Minikube again resumes the
same cluster; `minikube stop --profile=self-healing` stops it without deleting its
data.

### 2. Build and load the app image

```powershell
docker build -t self-healing-monitor:latest .
minikube image load self-healing-monitor:latest --profile=self-healing
```

### 3. Deploy the application and monitoring stack

```powershell
kubectl apply -f k8s-manifests/namespace.yaml
kubectl apply -f k8s-manifests/rbac.yaml
kubectl apply -f k8s-manifests/deployment.yaml
kubectl apply -f k8s-manifests/prometheus-deployment.yaml
kubectl apply -f k8s-manifests/kube-state-metrics.yaml
kubectl apply -f k8s-manifests/alertmanager-deployment.yaml
kubectl apply -f k8s-manifests/grafana-provisioning.yaml
kubectl create configmap grafana-dashboards --namespace monitoring --from-file=dashboard.json=grafana/dashboard.json --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f k8s-manifests/grafana-deployment.yaml
```

Wait for the workloads to become ready:

```powershell
kubectl get pods -n monitoring -w
```

In separate terminals, forward the services you want to view:

```powershell
kubectl port-forward -n monitoring svc/self-healing-monitor 5000:5000
kubectl port-forward -n monitoring svc/prometheus 9090:9090
kubectl port-forward -n monitoring svc/grafana 3000:3000
```

| Service | Local URL | Local credentials |
| --- | --- | --- |
| Monitor dashboard | http://localhost:5000 | None |
| Prometheus | http://localhost:9090 | None |
| Grafana | http://localhost:3000 | `admin` / `admin` |

The Grafana credentials in the sample manifest are for a local development cluster.
Replace them with a Kubernetes Secret before using the manifest in a shared cluster.
The Prometheus datasource and Kubernetes overview dashboard are provisioned from the
files in `grafana/` when Grafana starts.

### 4. Verify the deployment

```powershell
kubectl get pods,pvc -n monitoring
curl.exe http://localhost:5000/health
curl.exe http://localhost:5000/ready
```

`/health` reports whether the app process and database are available. `/ready`
returns success only when the app can also reach Kubernetes and accept healing work.
Check Prometheus **Status → Targets** to confirm that `kube-state-metrics` is up.

## Run the dashboard without a cluster

This mode is useful for UI and API development. It does not execute healing actions.

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
.\start_app.ps1
```

Open http://127.0.0.1:5000. Without a cluster, `/health` reports `degraded`,
`/ready` returns `503`, and `/webhook` returns `503` for valid alert payloads.
The dashboard, database history, and statistics API remain available.

On macOS or Linux, the equivalent local startup is:

```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
python -m src.main
```

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `PORT` | `5000` | HTTP listener port. |
| `DB_PATH` | `data/healing_history.db` in the repository | SQLite database location. The Kubernetes manifest uses `/data/healing_history.db`. |
| `DEBUG` | `false` | Enables Flask debug mode for local development only. |
| `WEB_CONCURRENCY` | `2` | Gunicorn worker count in the container. |
| `GUNICORN_THREADS` | `4` | Gunicorn threads per worker. |
| `KUBECONFIG` | Kubernetes client default | Optional kubeconfig path for local cluster access. In-cluster credentials are preferred in Kubernetes. |
| `WEBHOOK_TOKEN` | none | Shared secret `/webhook` requires, sent as `X-Webhook-Token` or `Authorization: Bearer <token>`. When it is unset the webhook refuses every request with `503`. |

The Kubernetes deployment stores the SQLite file on a 1 GiB persistent volume claim.
The application is configured as a single replica because SQLite is not a shared,
multi-writer database.

## HTTP API

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/` | Dashboard. |
| `GET` | `/health` | Liveness status and component state. |
| `GET` | `/ready` | Readiness status; requires working Kubernetes integration. |
| `POST` | `/webhook` | Alertmanager JSON webhook. |
| `GET` | `/api/history?limit=100` | Recent healing actions. |
| `GET` | `/api/stats` | Action totals, success rate, issue counts, and a live cluster inventory snapshot when Kubernetes is connected. |

The webhook expects an Alertmanager payload with `status: "firing"` and an `alerts`
array. Each alert should include `labels.alertname`, `labels.namespace`, and either
`labels.pod` or `labels.deployment` for the relevant operation.

The statistics response combines SQLite-backed action totals with a live `cluster`
snapshot. For example, the cluster object includes:

```json
{
  "updated_at": "2026-12-13T16:46:48Z",
  "pod_count": 12,
  "ready_pods": 12,
  "attention_pods": 0,
  "restart_count": 1,
  "deployment_count": 6,
  "ready_deployments": 6,
  "namespace_count": 5,
  "node_count": 1,
  "pods": [
    {
      "name": "kube-apiserver-self-healing",
      "namespace": "kube-system",
      "status": "Running",
      "ready": true,
      "ready_containers": 1,
      "total_containers": 1,
      "restart_count": 1,
      "node": "self-healing"
    }
  ]
}
```

These values are an example from the local Minikube cluster and will change as the
cluster changes. The `pods` list is capped at 10 rows; the aggregate counts cover all
pods, deployments, namespaces, and assigned nodes visible to the service account.

## Healing behavior

The handler chooses actions from the alert labels and available target information:

1. Restart a named pod by deleting it so its controller can recreate it.
2. For resource alerts with a deployment label, increase the replica count by one.
3. If earlier actions fail and a deployment is known, restore the prior ReplicaSet
   pod template.

Every attempt is recorded in the healing history. Review these actions and tune the
policy before connecting the service to workloads where automatic restarts, scaling,
or rollbacks could affect users.

The bundled Prometheus rules use kube-state-metrics and cover pod restarts, pod
readiness, and deployment replica health. The included rules do not collect CPU or
memory usage; add a compatible container metrics source and alert rules if those
signals are required.

## Tests

Install the requirements, then run the repository's unit and API checks:

```powershell
python test_comprehensive.py
```

The suite covers SQLite operations, alert classification, healing strategy order,
Flask endpoints, and error handling. `test_manual.py` and `test_webhook.py` exercise
the live service; run them only when a local app is available.

## Repository layout

```text
src/                    Flask app, alert logic, Kubernetes client, SQLite store
k8s-manifests/          App, RBAC, Prometheus, kube-state-metrics, Grafana, Alertmanager
prometheus/              Prometheus scrape config and alert rules
grafana/                 Dashboard definition
screenshots/             README product screenshots
Dockerfile               Non-root Gunicorn container
requirements.txt         Python dependencies
```

## Production hardening

The manifests are a starting point for a single-cluster deployment. Before using
them with production workloads:

- Set `WEBHOOK_TOKEN` and configure Alertmanager's webhook receiver to send it as
  `X-Webhook-Token`. The endpoint refuses every request while the variable is unset.
- Put TLS in front of the webhook and dashboard, and keep the dashboard itself off
  an untrusted network.
- Scope the self-healing ClusterRole to only the namespaces and resources that the
  service is expected to manage.
- Replace the sample Grafana password and the `latest` image tags with managed
  secrets and pinned, reviewed image versions.
- Back up the persistent volume and plan a database migration if action volume or
  retention grows beyond a single-node SQLite workload.
- Add action limits, audit procedures, and alert-specific policy before enabling
  automated scaling or rollback in production.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).
