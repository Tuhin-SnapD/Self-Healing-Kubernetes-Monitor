# Project Structure

```
self-healing-k8s-monitor/
│
├── src/                          # Python source code
│   ├── __init__.py              # Package initialization
│   ├── main.py                  # Flask application and webhook handler
│   ├── k8s_handler.py          # Kubernetes operations (restart, scale, rollback)
│   ├── alert_handler.py        # Alert processing and healing logic
│   └── db.py                   # SQLite database operations
│
├── prometheus/                  # Prometheus configuration
│   ├── prometheus.yml          # Main Prometheus configuration
│   ├── alert-rules.yml         # Alert rules definitions
│   └── alertmanager.yml        # Alertmanager configuration
│
├── grafana/                     # Grafana configuration
│   └── dashboard.json          # Grafana dashboard definition
│
├── k8s-manifests/              # Kubernetes deployment manifests
│   ├── namespace.yaml          # Monitoring namespace
│   ├── rbac.yaml               # RBAC permissions for the service
│   ├── deployment.yaml         # Self-healing monitor deployment
│   ├── prometheus-deployment.yaml
│   ├── alertmanager-deployment.yaml
│   └── grafana-deployment.yaml
│
├── Dockerfile                  # Container image definition
├── requirements.txt            # Python dependencies
├── .dockerignore              # Docker ignore patterns
├── .gitignore                 # Git ignore patterns
│
├── setup.sh                   # Setup script (Linux/Mac)
├── setup.ps1                  # Setup script (Windows)
├── test_webhook.py            # Test script for webhook endpoint
│
├── README.md                  # Main project documentation
├── QUICKSTART.md              # Quick start guide
├── PROJECT_STRUCTURE.md       # This file
└── LICENSE                    # MIT License
```

## Key Components

### Source Code (`src/`)

- **main.py**: Flask web application with:
  - Webhook endpoint for Alertmanager
  - Web dashboard for monitoring
  - REST API endpoints
  - Health check endpoint

- **k8s_handler.py**: Kubernetes client operations:
  - Pod restart (delete and recreate)
  - Deployment scaling
  - Deployment rollback
  - Pod and deployment status queries

- **alert_handler.py**: Alert processing logic:
  - Alert parsing and validation
  - Issue type detection
  - Healing strategy selection
  - Multi-strategy healing attempts

- **db.py**: Database operations:
  - SQLite database management
  - Healing action logging
  - Statistics and history queries
  - Cluster health metrics storage

### Configuration Files

- **Prometheus**: Metrics collection and alert rule definitions
- **Alertmanager**: Alert routing to webhook endpoint
- **Grafana**: Dashboard visualization configuration
- **Kubernetes Manifests**: Complete deployment configurations

### Scripts

- **setup.sh/setup.ps1**: Automated deployment scripts
- **test_webhook.py**: Test script for webhook functionality

## Data Flow

1. **Prometheus** scrapes metrics from Kubernetes pods
2. **Prometheus** evaluates alert rules
3. **Alertmanager** receives alerts and routes to webhook
4. **Self-Healing Monitor** receives webhook alert
5. **Alert Handler** processes alert and determines healing strategy
6. **K8s Handler** executes healing actions (restart/scale/rollback)
7. **Database** logs all actions and results
8. **Dashboard** displays real-time status and history

## Deployment Flow

1. Build Docker image
2. Load/push image to cluster
3. Deploy namespace and RBAC
4. Deploy self-healing monitor
5. Deploy Prometheus, Alertmanager, and Grafana
6. Configure port-forwarding for access
7. Test with sample alerts

