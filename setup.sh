#!/bin/bash

# Setup script for self-healing-k8s-monitor
# This script helps set up the project and deploy to Kubernetes

set -e

echo "🔄 Self-Healing Kubernetes Monitor - Setup Script"
echo "=================================================="

# Check prerequisites
echo ""
echo "📋 Checking prerequisites..."

if ! command -v kubectl &> /dev/null; then
    echo "❌ kubectl is not installed. Please install it first."
    exit 1
fi

if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install it first."
    exit 1
fi

echo "✅ Prerequisites check passed"

# Build Docker image
echo ""
echo "🐳 Building Docker image..."
docker build -t self-healing-monitor:latest .

# Check if we're using minikube or kind
if kubectl config current-context | grep -q "minikube"; then
    echo "📦 Loading image to minikube..."
    minikube image load self-healing-monitor:latest
elif kubectl config current-context | grep -q "kind"; then
    echo "📦 Loading image to kind..."
    kind load docker-image self-healing-monitor:latest
else
    echo "⚠️  Not using minikube or kind. Make sure the image is available in your cluster."
fi

# Deploy to Kubernetes
echo ""
echo "☸️  Deploying to Kubernetes..."

kubectl apply -f k8s-manifests/namespace.yaml
kubectl apply -f k8s-manifests/rbac.yaml
kubectl apply -f k8s-manifests/deployment.yaml
kubectl apply -f k8s-manifests/prometheus-deployment.yaml
kubectl apply -f k8s-manifests/kube-state-metrics.yaml
kubectl apply -f k8s-manifests/alertmanager-deployment.yaml
kubectl apply -f k8s-manifests/grafana-provisioning.yaml
kubectl create configmap grafana-dashboards --namespace monitoring --from-file=dashboard.json=grafana/dashboard.json --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f k8s-manifests/grafana-deployment.yaml

echo ""
echo "⏳ Waiting for deployments to be ready..."
kubectl wait --for=condition=available --timeout=300s deployment/self-healing-monitor -n monitoring || true
kubectl wait --for=condition=available --timeout=300s deployment/prometheus -n monitoring || true
kubectl wait --for=condition=available --timeout=300s deployment/kube-state-metrics -n monitoring || true
kubectl wait --for=condition=available --timeout=300s deployment/alertmanager -n monitoring || true
kubectl wait --for=condition=available --timeout=300s deployment/grafana -n monitoring || true

echo ""
echo "✅ Deployment complete!"
echo ""
echo "📊 Access the services:"
echo "  Dashboard:    kubectl port-forward -n monitoring svc/self-healing-monitor 5000:5000"
echo "  Prometheus:   kubectl port-forward -n monitoring svc/prometheus 9090:9090"
echo "  Grafana:      kubectl port-forward -n monitoring svc/grafana 3000:3000"
echo ""
echo "🎉 Setup complete!"

