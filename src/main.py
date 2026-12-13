"""
Main Flask application for self-healing Kubernetes monitor.
Provides webhook endpoint for Alertmanager and web dashboard.
"""
import os
import logging
from flask import Flask, request, jsonify, render_template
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
        return _render_dashboard(stats, history)
    
    try:
        stats = db.get_statistics()
        history = db.get_healing_history(limit=50)
        return _render_dashboard(stats, history)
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
        return _render_dashboard(stats, history)


def _render_dashboard(stats, history):
    """Render the operations dashboard with current component state."""
    return render_template(
        'dashboard.html',
        stats=stats,
        history=history,
        kubernetes_connected=k8s_handler is not None,
        database_ready=db is not None,
        healing_enabled=alert_handler is not None,
    )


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

