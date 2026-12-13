# Setup script for self-healing-k8s-monitor (PowerShell)
# This script helps set up the project and deploy to Kubernetes

Write-Host "🔄 Self-Healing Kubernetes Monitor - Setup Script" -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan

# Check prerequisites
Write-Host ""
Write-Host "📋 Checking prerequisites..." -ForegroundColor Yellow

if (-not (Get-Command kubectl -ErrorAction SilentlyContinue)) {
    Write-Host "❌ kubectl is not installed. Please install it first." -ForegroundColor Red
    exit 1
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Host "❌ Docker is not installed. Please install it first." -ForegroundColor Red
    exit 1
}

Write-Host "✅ Prerequisites check passed" -ForegroundColor Green

# Build Docker image
Write-Host ""
Write-Host "🐳 Building Docker image..." -ForegroundColor Yellow
docker build -t self-healing-monitor:latest .

# Check if we're using minikube or kind
$context = kubectl config current-context
if ($context -match "minikube") {
    Write-Host "📦 Loading image to minikube..." -ForegroundColor Yellow
    minikube image load self-healing-monitor:latest
} elseif ($context -match "kind") {
    Write-Host "📦 Loading image to kind..." -ForegroundColor Yellow
    kind load docker-image self-healing-monitor:latest
} else {
    Write-Host "⚠️  Not using minikube or kind. Make sure the image is available in your cluster." -ForegroundColor Yellow
}

# Deploy to Kubernetes
Write-Host ""
Write-Host "☸️  Deploying to Kubernetes..." -ForegroundColor Yellow

kubectl apply -f k8s-manifests/namespace.yaml
kubectl apply -f k8s-manifests/rbac.yaml
kubectl apply -f k8s-manifests/deployment.yaml
kubectl apply -f k8s-manifests/prometheus-deployment.yaml
kubectl apply -f k8s-manifests/kube-state-metrics.yaml
kubectl apply -f k8s-manifests/alertmanager-deployment.yaml
kubectl apply -f k8s-manifests/grafana-provisioning.yaml
kubectl create configmap grafana-dashboards --namespace monitoring --from-file=dashboard.json=grafana/dashboard.json --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f k8s-manifests/grafana-deployment.yaml

Write-Host ""
Write-Host "⏳ Waiting for deployments to be ready..." -ForegroundColor Yellow
kubectl wait --for=condition=available --timeout=300s deployment/self-healing-monitor -n monitoring 2>$null
kubectl wait --for=condition=available --timeout=300s deployment/prometheus -n monitoring 2>$null
kubectl wait --for=condition=available --timeout=300s deployment/kube-state-metrics -n monitoring 2>$null
kubectl wait --for=condition=available --timeout=300s deployment/alertmanager -n monitoring 2>$null
kubectl wait --for=condition=available --timeout=300s deployment/grafana -n monitoring 2>$null

Write-Host ""
Write-Host "✅ Deployment complete!" -ForegroundColor Green
Write-Host ""
Write-Host "📊 Access the services:" -ForegroundColor Cyan
Write-Host "  Dashboard:    kubectl port-forward -n monitoring svc/self-healing-monitor 5000:5000"
Write-Host "  Prometheus:   kubectl port-forward -n monitoring svc/prometheus 9090:9090"
Write-Host "  Grafana:      kubectl port-forward -n monitoring svc/grafana 3000:3000"
Write-Host ""
Write-Host "🎉 Setup complete!" -ForegroundColor Green

