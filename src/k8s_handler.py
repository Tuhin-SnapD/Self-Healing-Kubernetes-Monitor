"""
Kubernetes handler module for pod operations and deployments.
Handles pod restarts, scaling, and rollbacks.
"""
from kubernetes import client, config
from kubernetes.client.rest import ApiException
import logging
from typing import Optional, Dict, Tuple

logger = logging.getLogger(__name__)


class KubernetesHandler:
    """Handler for Kubernetes operations."""
    
    def __init__(self):
        """Initialize Kubernetes client."""
        try:
            # Try to load in-cluster config first
            config.load_incluster_config()
            logger.info("Loaded in-cluster Kubernetes config")
        except config.ConfigException:
            try:
                # Fall back to kubeconfig file
                config.load_kube_config()
                logger.info("Loaded kubeconfig file")
            except config.ConfigException as e:
                logger.error(f"Failed to load Kubernetes config: {e}")
                raise
        
        self.v1 = client.CoreV1Api()
        self.apps_v1 = client.AppsV1Api()
    
    def get_pod_info(self, namespace: str, pod_name: str) -> Optional[Dict]:
        """Get information about a specific pod."""
        try:
            pod = self.v1.read_namespaced_pod(name=pod_name, namespace=namespace)
            return {
                'name': pod.metadata.name,
                'namespace': pod.metadata.namespace,
                'status': pod.status.phase,
                'restart_count': sum(container.restart_count for container in pod.status.container_statuses or []),
                'deployment': self._get_deployment_from_pod(namespace, pod_name)
            }
        except ApiException as e:
            logger.error(f"Error getting pod info: {e}")
            return None
    
    def _get_deployment_from_pod(self, namespace: str, pod_name: str) -> Optional[str]:
        """Get deployment name from pod labels."""
        try:
            pod = self.v1.read_namespaced_pod(name=pod_name, namespace=namespace)
            labels = pod.metadata.labels or {}
            
            # Check for common deployment labels
            for label_key in ['app', 'app.kubernetes.io/name', 'k8s-app']:
                if label_key in labels:
                    app_name = labels[label_key]
                    # Try to find deployment with this label
                    deployments = self.apps_v1.list_namespaced_deployment(
                        namespace=namespace,
                        label_selector=f"{label_key}={app_name}"
                    )
                    if deployments.items:
                        return deployments.items[0].metadata.name
            
            # Try to get from owner references
            if pod.metadata.owner_references:
                for owner in pod.metadata.owner_references:
                    if owner.kind == 'ReplicaSet':
                        rs = self.apps_v1.read_namespaced_replica_set(
                            name=owner.name,
                            namespace=namespace
                        )
                        if rs.metadata.owner_references:
                            for rs_owner in rs.metadata.owner_references:
                                if rs_owner.kind == 'Deployment':
                                    return rs_owner.name
        except Exception as e:
            logger.warning(f"Could not determine deployment from pod: {e}")
        
        return None
    
    def restart_pod(self, namespace: str, pod_name: str) -> Tuple[bool, str]:
        """Restart a pod by deleting it (Kubernetes will recreate it)."""
        try:
            logger.info(f"Restarting pod {pod_name} in namespace {namespace}")
            self.v1.delete_namespaced_pod(
                name=pod_name,
                namespace=namespace,
                grace_period_seconds=30
            )
            return True, f"Pod {pod_name} deleted successfully, will be recreated"
        except ApiException as e:
            error_msg = f"Failed to restart pod {pod_name}: {e.reason}"
            logger.error(error_msg)
            return False, error_msg
    
    def scale_deployment(self, namespace: str, deployment_name: str, replicas: int) -> Tuple[bool, str]:
        """Scale a deployment to a specific number of replicas."""
        try:
            logger.info(f"Scaling deployment {deployment_name} to {replicas} replicas")
            
            # Get current deployment
            deployment = self.apps_v1.read_namespaced_deployment(
                name=deployment_name,
                namespace=namespace
            )
            
            # Update replica count
            deployment.spec.replicas = replicas
            self.apps_v1.patch_namespaced_deployment_scale(
                name=deployment_name,
                namespace=namespace,
                body={'spec': {'replicas': replicas}}
            )
            
            return True, f"Deployment {deployment_name} scaled to {replicas} replicas"
        except ApiException as e:
            error_msg = f"Failed to scale deployment {deployment_name}: {e.reason}"
            logger.error(error_msg)
            return False, error_msg
    
    def rollback_deployment(self, namespace: str, deployment_name: str) -> Tuple[bool, str]:
        """Rollback a deployment to the previous revision."""
        try:
            logger.info(f"Rolling back deployment {deployment_name} in namespace {namespace}")
            
            # Get deployment rollout history
            from kubernetes.client import V1DeploymentRollback
            
            # Use kubectl rollout undo equivalent
            # We'll use the API to get revisions and rollback
            deployment = self.apps_v1.read_namespaced_deployment(
                name=deployment_name,
                namespace=namespace
            )
            
            # Get replica sets for this deployment
            labels = deployment.spec.selector.match_labels
            label_selector = ','.join([f"{k}={v}" for k, v in labels.items()])
            
            replica_sets = self.apps_v1.list_namespaced_replica_set(
                namespace=namespace,
                label_selector=label_selector
            )
            
            if len(replica_sets.items) < 2:
                return False, "No previous revision found to rollback to"
            
            # Find the previous replica set (not the current one)
            current_rs = None
            for rs in replica_sets.items:
                if rs.metadata.owner_references:
                    for owner in rs.metadata.owner_references:
                        if owner.kind == 'Deployment' and owner.name == deployment_name:
                            if rs.status.replicas > 0:
                                current_rs = rs
                                break
            
            # Get the previous replica set
            previous_rs = None
            for rs in replica_sets.items:
                if rs.metadata.name != current_rs.metadata.name:
                    previous_rs = rs
                    break
            
            if not previous_rs:
                return False, "Could not find previous revision"
            
            # Update deployment to use previous replica set's template
            deployment.spec.template = previous_rs.spec.template
            self.apps_v1.patch_namespaced_deployment(
                name=deployment_name,
                namespace=namespace,
                body=deployment
            )
            
            return True, f"Deployment {deployment_name} rolled back to previous revision"
        except ApiException as e:
            error_msg = f"Failed to rollback deployment {deployment_name}: {e.reason}"
            logger.error(error_msg)
            return False, error_msg
    
    def get_deployment_status(self, namespace: str, deployment_name: str) -> Optional[Dict]:
        """Get deployment status information."""
        try:
            deployment = self.apps_v1.read_namespaced_deployment(
                name=deployment_name,
                namespace=namespace
            )
            return {
                'name': deployment.metadata.name,
                'namespace': deployment.metadata.namespace,
                'replicas': deployment.spec.replicas,
                'ready_replicas': deployment.status.ready_replicas or 0,
                'available_replicas': deployment.status.available_replicas or 0,
                'unavailable_replicas': deployment.status.unavailable_replicas or 0
            }
        except ApiException as e:
            logger.error(f"Error getting deployment status: {e}")
            return None

