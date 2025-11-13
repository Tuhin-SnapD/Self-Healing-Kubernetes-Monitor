# Starting the Self-Healing K8s Monitor

## Current Status

The Flask application is starting in the background. Here's what you need to know:

## Option 1: Run Locally (Dashboard Only)

The Flask app can run locally to show the dashboard, but it won't be able to interact with Kubernetes until Docker/Kubernetes is set up.

**Access the dashboard:**
- Open your browser and go to: http://localhost:5000
- The dashboard will show, but Kubernetes operations will be disabled

## Option 2: Full Kubernetes Deployment

For full functionality, you need:

### 1. Start Docker Desktop

Docker Desktop has been installed. You need to:
1. Open Docker Desktop from the Start menu
2. Wait for it to fully start (whale icon in system tray)
3. Go to Settings → Kubernetes
4. Enable Kubernetes
5. Click "Apply & Restart"
6. Wait for Kubernetes to start (this takes a few minutes)

### 2. Verify Docker is Running

Open a new PowerShell window and run:
```powershell
docker ps
```

If this works, Docker is ready.

### 3. Build and Deploy

Once Docker and Kubernetes are ready, run:

```powershell
cd c:\Dev\janhavi1

# Build the Docker image
docker build -t self-healing-monitor:latest .

# Deploy to Kubernetes
.\setup.ps1
```

Or manually:
```powershell
kubectl apply -f k8s-manifests/namespace.yaml
kubectl apply -f k8s-manifests/rbac.yaml
kubectl apply -f k8s-manifests/deployment.yaml
kubectl apply -f k8s-manifests/prometheus-deployment.yaml
kubectl apply -f k8s-manifests/alertmanager-deployment.yaml
kubectl apply -f k8s-manifests/grafana-deployment.yaml
```

### 4. Access Services

```powershell
# Dashboard
kubectl port-forward -n monitoring svc/self-healing-monitor 5000:5000

# Prometheus
kubectl port-forward -n monitoring svc/prometheus 9090:9090

# Grafana
kubectl port-forward -n monitoring svc/grafana 3000:3000
```

## Quick Test

Test the webhook endpoint:
```powershell
python test_webhook.py
```

## Troubleshooting

### Docker not found
- Restart your PowerShell window after Docker Desktop installation
- Or add Docker to PATH manually

### Kubernetes not enabled
- Open Docker Desktop → Settings → Kubernetes
- Check "Enable Kubernetes"
- Click "Apply & Restart"

### App not starting
- Check if port 5000 is already in use
- Check logs: The app should show startup messages

## Current Running App

The Flask app is currently running in the background. You can:
- Access http://localhost:5000 to see the dashboard
- The app will show errors for Kubernetes operations until K8s is set up
- This is normal - the dashboard will still work for viewing

