# Quick Start Guide

This guide will help you get the Self-Healing Kubernetes Monitor up and running quickly.

## Prerequisites

Before you begin, ensure you have:

- A Kubernetes cluster (v1.20+) running
- `kubectl` configured to access your cluster
- Docker installed and running
- `kubectl` access to your cluster

To run the dashboard locally before setting up a cluster:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
.\start_app.ps1
```

Open http://127.0.0.1:5000. Start Minikube first (`minikube start`) to enable
Kubernetes healing from the local app.

## Step 1: Clone and Navigate

```bash
git clone https://github.com/yourusername/self-healing-k8s-monitor.git
cd self-healing-k8s-monitor
```

## Step 2: Build the Docker Image

```bash
docker build -t self-healing-monitor:latest .
```

## Step 3: Load Image to Cluster

### For Minikube:
```bash
minikube image load self-healing-monitor:latest
```

### For Kind:
```bash
kind load docker-image self-healing-monitor:latest
```

### For Other Clusters:
Push the image to a registry accessible by your cluster:
```bash
docker tag self-healing-monitor:latest your-registry/self-healing-monitor:latest
docker push your-registry/self-healing-monitor:latest
```

Then update `k8s-manifests/deployment.yaml` to use your registry image.

## Step 4: Deploy to Kubernetes

Deploy all components:

```bash
# Create namespace
kubectl apply -f k8s-manifests/namespace.yaml

# Create RBAC
kubectl apply -f k8s-manifests/rbac.yaml

# Deploy self-healing monitor
kubectl apply -f k8s-manifests/deployment.yaml

# Deploy monitoring stack
kubectl apply -f k8s-manifests/prometheus-deployment.yaml
kubectl apply -f k8s-manifests/kube-state-metrics.yaml
kubectl apply -f k8s-manifests/alertmanager-deployment.yaml
kubectl apply -f k8s-manifests/grafana-provisioning.yaml
kubectl create configmap grafana-dashboards --namespace monitoring --from-file=dashboard.json=grafana/dashboard.json --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f k8s-manifests/grafana-deployment.yaml
```

Or use the setup script:

**Linux/Mac:**
```bash
chmod +x setup.sh
./setup.sh
```

**Windows (PowerShell):**
```powershell
.\setup.ps1
```

## Step 5: Verify Deployment

Check that all pods are running:

```bash
kubectl get pods -n monitoring
```

You should see:
- `self-healing-monitor-xxx`
- `prometheus-xxx`
- `kube-state-metrics-xxx`
- `alertmanager-xxx`
- `grafana-xxx`

## Step 6: Access the Services

### Self-Healing Dashboard

```bash
kubectl port-forward -n monitoring svc/self-healing-monitor 5000:5000
```

Open http://localhost:5000 in your browser.

### Prometheus

```bash
kubectl port-forward -n monitoring svc/prometheus 9090:9090
```

Open http://localhost:9090 in your browser.

### Grafana

```bash
kubectl port-forward -n monitoring svc/grafana 3000:3000
```

Open http://localhost:3000 in your browser (admin/admin).

## Step 7: Test the System

### Test the Webhook

```bash
python test_webhook.py
```

Or manually:

```bash
curl -X POST http://localhost:5000/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "version": "4",
    "status": "firing",
    "alerts": [{
      "status": "firing",
      "labels": {
        "alertname": "PodCrashLooping",
        "namespace": "default",
        "pod": "test-pod"
      },
      "annotations": {
        "summary": "Test alert"
      }
    }]
  }'
```

### Create a Test Pod to Trigger Alerts

```bash
# Create a pod that will crash
kubectl run test-crash-pod --image=busybox --restart=Never -- /bin/sh -c "sleep 5; exit 1"
```

This pod will crash and restart, potentially triggering alerts.

## Troubleshooting

### Pods Not Starting

Check pod logs:
```bash
kubectl logs -n monitoring deployment/self-healing-monitor
```

### RBAC Issues

Verify service account has permissions:
```bash
kubectl auth can-i delete pods --as=system:serviceaccount:monitoring:self-healing-monitor -n default
```

### Image Pull Errors

If using a private registry, create a secret:
```bash
kubectl create secret docker-registry regcred \
  --docker-server=your-registry \
  --docker-username=your-username \
  --docker-password=your-password \
  -n monitoring
```

Then update `deployment.yaml` to include:
```yaml
imagePullSecrets:
  - name: regcred
```

## Next Steps

1. Configure custom alert rules in `prometheus/alert-rules.yml`
2. Customize healing strategies in `src/alert_handler.py`
3. Set up persistent storage for the database
4. Configure ingress for external access
5. Set up monitoring for the monitoring stack itself!

## Support

For issues or questions, please open an issue on GitHub.

