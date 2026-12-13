"""
Main Flask application for self-healing Kubernetes monitor.
Provides webhook endpoint for Alertmanager and web dashboard.
"""
import os
import logging
from flask import Flask, request, jsonify, render_template_string
from datetime import datetime
try:
    from .alert_handler import AlertHandler
    from .db import HealingDB
except ImportError:
    # For direct execution
    from alert_handler import AlertHandler
    from db import HealingDB

try:
    from .k8s_handler import KubernetesHandler
except ImportError as exc:
    KubernetesHandler = None
    K8S_IMPORT_ERROR = exc
else:
    K8S_IMPORT_ERROR = None

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Initialize the database independently so the dashboard and history API can
# run locally even when no Kubernetes cluster is configured.
db = None
k8s_handler = None
alert_handler = None
try:
    db = HealingDB()
except Exception as e:
    logger.exception("Failed to initialize database: %s", e)

if KubernetesHandler is not None:
    try:
        k8s_handler = KubernetesHandler()
    except Exception as e:
        logger.warning("Kubernetes integration is unavailable: %s", e)
else:
    logger.warning("Kubernetes client is unavailable: %s", K8S_IMPORT_ERROR)

if db is not None and k8s_handler is not None:
    alert_handler = AlertHandler(k8s_handler, db)
    logger.info("Initialized Kubernetes handler and database")
elif db is not None:
    logger.info("Initialized local dashboard and database; healing is disabled")


# HTML template for dashboard
DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Self-Healing K8s Monitor</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 1400px;
            margin: 0 auto;
        }
        .header {
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            margin-bottom: 20px;
        }
        .header h1 {
            color: #333;
            margin-bottom: 10px;
        }
        .header p {
            color: #666;
        }
        .stats {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-bottom: 20px;
        }
        .stat-card {
            background: white;
            padding: 25px;
            border-radius: 10px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
        }
        .stat-card h3 {
            color: #666;
            font-size: 14px;
            text-transform: uppercase;
            margin-bottom: 10px;
        }
        .stat-card .value {
            font-size: 36px;
            font-weight: bold;
            color: #667eea;
        }
        .stat-card.success .value {
            color: #10b981;
        }
        .stat-card.warning .value {
            color: #f59e0b;
        }
        .stat-card.error .value {
            color: #ef4444;
        }
        .history {
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
        }
        .history h2 {
            color: #333;
            margin-bottom: 20px;
        }
        table {
            width: 100%;
            border-collapse: collapse;
        }
        th, td {
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #eee;
        }
        th {
            background: #f8f9fa;
            color: #666;
            font-weight: 600;
            text-transform: uppercase;
            font-size: 12px;
        }
        tr:hover {
            background: #f8f9fa;
        }
        .badge {
            display: inline-block;
            padding: 4px 12px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: 600;
        }
        .badge.success {
            background: #d1fae5;
            color: #065f46;
        }
        .badge.failed {
            background: #fee2e2;
            color: #991b1b;
        }
        .badge.warning {
            background: #fef3c7;
            color: #92400e;
        }
        .refresh-btn {
            background: #667eea;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 5px;
            cursor: pointer;
            font-size: 14px;
            margin-bottom: 20px;
        }
        .refresh-btn:hover {
            background: #5568d3;
        }
        .auto-refresh {
            color: #666;
            font-size: 12px;
            margin-top: 10px;
        }
    </style>
    <script>
        function refreshData() {
            location.reload();
        }
        // Auto-refresh every 30 seconds
        setInterval(refreshData, 30000);
    </script>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🔄 Self-Healing Kubernetes Monitor</h1>
            <p>Automated cluster health monitoring and healing system</p>
        </div>
        
        <div class="stats">
            <div class="stat-card">
                <h3>Total Actions</h3>
                <div class="value">{{ stats.total_actions }}</div>
            </div>
            <div class="stat-card success">
                <h3>Successful</h3>
                <div class="value">{{ stats.successful_actions }}</div>
            </div>
            <div class="stat-card error">
                <h3>Failed</h3>
                <div class="value">{{ stats.failed_actions }}</div>
            </div>
            <div class="stat-card warning">
                <h3>Success Rate</h3>
                <div class="value">{{ "%.1f"|format(stats.success_rate) }}%</div>
            </div>
        </div>
        
        <div class="history">
            <h2>Healing History</h2>
            <button class="refresh-btn" onclick="refreshData()">🔄 Refresh</button>
            <div class="auto-refresh">Auto-refreshing every 30 seconds</div>
            <table>
                <thead>
                    <tr>
                        <th>Timestamp</th>
                        <th>Alert</th>
                        <th>Namespace</th>
                        <th>Pod/Deployment</th>
                        <th>Issue Type</th>
                        <th>Action</th>
                        <th>Status</th>
                    </tr>
                </thead>
                <tbody>
                    {% for action in history %}
                    <tr>
                        <td>{{ action.timestamp }}</td>
                        <td><strong>{{ action.alert_name }}</strong></td>
                        <td>{{ action.namespace or 'N/A' }}</td>
                        <td>{{ action.pod_name or action.deployment_name or 'N/A' }}</td>
                        <td>{{ action.issue_type }}</td>
                        <td>{{ action.action_taken }}</td>
                        <td>
                            <span class="badge {{ action.status }}">
                                {{ action.status }}
                            </span>
                        </td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>
</body>
</html>
"""


@app.route('/')
def dashboard():
    """Render the main dashboard."""
    if not db:
        # Return demo data if database not initialized
        stats = {
            'total_actions': 0,
            'successful_actions': 0,
            'failed_actions': 0,
            'success_rate': 0,
            'issue_breakdown': {}
        }
        history = []
        return render_template_string(DASHBOARD_HTML, stats=stats, history=history)
    
    try:
        stats = db.get_statistics()
        history = db.get_healing_history(limit=50)
        return render_template_string(DASHBOARD_HTML, stats=stats, history=history)
    except Exception as e:
        logger.error(f"Error rendering dashboard: {e}")
        # Return demo data on error
        stats = {
            'total_actions': 0,
            'successful_actions': 0,
            'failed_actions': 0,
            'success_rate': 0,
            'issue_breakdown': {}
        }
        history = []
        return render_template_string(DASHBOARD_HTML, stats=stats, history=history)


@app.route('/health', methods=['GET'])
def health():
    """Liveness endpoint: the process is healthy when its database is usable."""
    database_ready = db is not None
    integration_ready = alert_handler is not None
    status = 'unhealthy' if not database_ready else ('healthy' if integration_ready else 'degraded')
    return jsonify({
        'status': status,
        'timestamp': datetime.utcnow().isoformat(),
        'k8s_handler': k8s_handler is not None,
        'db': database_ready,
        'healing_enabled': integration_ready,
    }), (200 if database_ready else 503)


@app.route('/ready', methods=['GET'])
def ready():
    """Readiness endpoint: only accept alerts when healing is configured."""
    ready_to_heal = db is not None and alert_handler is not None
    return jsonify({
        'status': 'ready' if ready_to_heal else 'not_ready',
        'db': db is not None,
        'k8s_handler': k8s_handler is not None,
        'healing_enabled': ready_to_heal,
    }), (200 if ready_to_heal else 503)


@app.route('/webhook', methods=['POST'])
def webhook():
    """
    Webhook endpoint for Alertmanager.
    Receives Prometheus alerts and triggers healing actions.
    """
    try:
        if not request.is_json:
            return jsonify({'error': 'Content-Type must be application/json'}), 400
        alert_data = request.get_json(silent=True)
        if not isinstance(alert_data, dict):
            return jsonify({'error': 'Request body must be a JSON object'}), 400
        if not alert_handler:
            return jsonify({'error': 'Kubernetes healing is unavailable'}), 503
        logger.info(f"Received alert webhook: {alert_data}")
        
        result = alert_handler.process_alert(alert_data)
        
        return jsonify({
            'status': 'processed',
            'result': result,
            'timestamp': datetime.utcnow().isoformat()
        }), 200
    except Exception as e:
        logger.error(f"Error processing webhook: {e}", exc_info=True)
        return jsonify({
            'status': 'error',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }), 500


@app.route('/api/history', methods=['GET'])
def api_history():
    """API endpoint to get healing history."""
    if not db:
        return jsonify({'error': 'Database not initialized'}), 500
    
    try:
        limit = request.args.get('limit', 100, type=int)
        history = db.get_healing_history(limit=limit)
        return jsonify({'history': history}), 200
    except Exception as e:
        logger.error(f"Error getting history: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/stats', methods=['GET'])
def api_stats():
    """API endpoint to get statistics."""
    if not db:
        return jsonify({'error': 'Database not initialized'}), 500
    
    try:
        stats = db.get_statistics()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    debug = os.getenv('DEBUG', 'False').lower() == 'true'
    app.run(host='0.0.0.0', port=port, debug=debug)

