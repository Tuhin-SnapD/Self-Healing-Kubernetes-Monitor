"""
Alert handler module for processing Prometheus alerts.
Handles incoming webhook alerts from Alertmanager.
"""
from __future__ import annotations

import logging
from typing import Dict, Optional, TYPE_CHECKING
from .db import HealingDB

if TYPE_CHECKING:
    from .k8s_handler import KubernetesHandler

logger = logging.getLogger(__name__)


class AlertHandler:
    """Handler for processing Prometheus alerts."""
    
    def __init__(self, k8s_handler: KubernetesHandler, db: HealingDB):
        """Initialize alert handler with Kubernetes and database handlers."""
        self.k8s_handler = k8s_handler
        self.db = db
    
    def process_alert(self, alert_data: Dict) -> Dict:
        """
        Process an incoming alert from Alertmanager.
        
        Expected alert format:
        {
            "version": "4",
            "groupKey": "...",
            "status": "firing",
            "receiver": "...",
            "alerts": [
                {
                    "status": "firing",
                    "labels": {
                        "alertname": "PodCrashLooping",
                        "namespace": "default",
                        "pod": "my-pod-123"
                    },
                    "annotations": {
                        "summary": "...",
                        "description": "..."
                    }
                }
            ]
        }
        """
        result = {
            'processed': False,
            'actions_taken': [],
            'errors': []
        }
        
        if alert_data.get('status') != 'firing':
            logger.info("Alert status is not 'firing', skipping")
            return result
        
        alerts = alert_data.get('alerts', [])
        if not alerts:
            logger.warning("No alerts in alert data")
            return result
        
        for alert in alerts:
            if alert.get('status') != 'firing':
                continue
            
            labels = alert.get('labels', {})
            annotations = alert.get('annotations', {})
            
            alert_name = labels.get('alertname', 'Unknown')
            namespace = labels.get('namespace', 'default')
            pod_name = labels.get('pod')
            deployment_name = labels.get('deployment')
            
            logger.info(f"Processing alert: {alert_name} for pod {pod_name} in namespace {namespace}")
            
            # Determine issue type from alert name
            issue_type = self._determine_issue_type(alert_name, labels, annotations)
            
            # Try to get deployment name if not provided
            if not deployment_name and pod_name:
                pod_info = self.k8s_handler.get_pod_info(namespace, pod_name)
                if pod_info and pod_info.get('deployment'):
                    deployment_name = pod_info['deployment']
            
            # Attempt healing actions
            action_result = self._attempt_healing(
                alert_name=alert_name,
                namespace=namespace,
                pod_name=pod_name,
                deployment_name=deployment_name,
                issue_type=issue_type,
                labels=labels,
                annotations=annotations
            )
            
            result['actions_taken'].append(action_result)
            result['processed'] = True
            
            if action_result.get('error'):
                result['errors'].append(action_result['error'])
        
        return result
    
    def _determine_issue_type(self, alert_name: str, labels: Dict, annotations: Dict) -> str:
        """Determine the type of issue from alert name and labels."""
        alert_name_lower = alert_name.lower()
        
        if 'crash' in alert_name_lower or 'restart' in alert_name_lower:
            return 'pod_crash_looping'
        elif 'cpu' in alert_name_lower or 'high_cpu' in alert_name_lower:
            return 'high_cpu_usage'
        elif 'memory' in alert_name_lower or 'oom' in alert_name_lower:
            return 'high_memory_usage'
        elif 'latency' in alert_name_lower or 'slow' in alert_name_lower:
            return 'high_latency'
        elif 'down' in alert_name_lower or 'unavailable' in alert_name_lower:
            return 'service_down'
        else:
            return 'unknown'
    
    def _attempt_healing(self, alert_name: str, namespace: str, pod_name: Optional[str],
                        deployment_name: Optional[str], issue_type: str,
                        labels: Dict, annotations: Dict) -> Dict:
        """Attempt to heal the issue based on type."""
        action_result = {
            'alert_name': alert_name,
            'namespace': namespace,
            'pod_name': pod_name,
            'deployment_name': deployment_name,
            'issue_type': issue_type,
            'actions': [],
            'status': 'failed',
            'error': None
        }
        
        try:
            # Strategy 1: Restart the pod if available
            if pod_name:
                success, message = self.k8s_handler.restart_pod(namespace, pod_name)
                action_result['actions'].append({
                    'action': 'restart_pod',
                    'success': success,
                    'message': message
                })
                
                if success:
                    self.db.log_healing_action(
                        alert_name=alert_name,
                        namespace=namespace,
                        pod_name=pod_name,
                        deployment_name=deployment_name,
                        issue_type=issue_type,
                        action_taken='restart_pod',
                        status='success',
                        details={'message': message}
                    )
                    action_result['status'] = 'success'
                    return action_result
            
            # Strategy 2: Scale deployment if available
            if deployment_name and issue_type in ['high_cpu_usage', 'high_memory_usage', 'high_latency']:
                # Get current deployment status
                deployment_status = self.k8s_handler.get_deployment_status(namespace, deployment_name)
                if deployment_status:
                    current_replicas = deployment_status.get('replicas', 1)
                    # Scale up by 1 to handle load
                    new_replicas = current_replicas + 1
                    success, message = self.k8s_handler.scale_deployment(
                        namespace, deployment_name, new_replicas
                    )
                    action_result['actions'].append({
                        'action': 'scale_deployment',
                        'success': success,
                        'message': message
                    })
                    
                    if success:
                        self.db.log_healing_action(
                            alert_name=alert_name,
                            namespace=namespace,
                            pod_name=pod_name,
                            deployment_name=deployment_name,
                            issue_type=issue_type,
                            action_taken=f'scale_deployment_to_{new_replicas}',
                            status='success',
                            details={'message': message, 'old_replicas': current_replicas, 'new_replicas': new_replicas}
                        )
                        action_result['status'] = 'success'
                        return action_result
            
            # Strategy 3: Rollback deployment if restart failed
            if deployment_name:
                success, message = self.k8s_handler.rollback_deployment(namespace, deployment_name)
                action_result['actions'].append({
                    'action': 'rollback_deployment',
                    'success': success,
                    'message': message
                })
                
                if success:
                    self.db.log_healing_action(
                        alert_name=alert_name,
                        namespace=namespace,
                        pod_name=pod_name,
                        deployment_name=deployment_name,
                        issue_type=issue_type,
                        action_taken='rollback_deployment',
                        status='success',
                        details={'message': message}
                    )
                    action_result['status'] = 'success'
                    return action_result
            
            # If all strategies failed
            error_msg = "All healing strategies failed"
            action_result['error'] = error_msg
            self.db.log_healing_action(
                alert_name=alert_name,
                namespace=namespace,
                pod_name=pod_name,
                deployment_name=deployment_name,
                issue_type=issue_type,
                action_taken='none',
                status='failed',
                details={'error': error_msg}
            )
            
        except Exception as e:
            error_msg = f"Error during healing attempt: {str(e)}"
            logger.error(error_msg, exc_info=True)
            action_result['error'] = error_msg
            
            self.db.log_healing_action(
                alert_name=alert_name,
                namespace=namespace,
                pod_name=pod_name,
                deployment_name=deployment_name,
                issue_type=issue_type,
                action_taken='error',
                status='failed',
                details={'error': error_msg}
            )
        
        return action_result

