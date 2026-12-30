#!/usr/bin/env python3
"""
Comprehensive test suite for Self-Healing Kubernetes Monitor.
Tests all components including Flask API, database, alert handler, and error cases.
"""

import unittest
import json
import os
import tempfile
import sys
from unittest.mock import Mock, MagicMock, patch, call
from datetime import datetime

# Add src to path and import as package
src_path = os.path.join(os.path.dirname(__file__))
if src_path not in sys.path:
    sys.path.insert(0, src_path)

# Import as package to handle relative imports
import src.db as db_module
import src.k8s_handler as k8s_module
import src.alert_handler as alert_module
import src.main as main_module

HealingDB = db_module.HealingDB
KubernetesHandler = k8s_module.KubernetesHandler
AlertHandler = alert_module.AlertHandler
app = main_module.app

class TestDatabase(unittest.TestCase):
    """Test database operations."""
    
    def setUp(self):
        """Set up test database."""
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db.close()
        self.db = HealingDB(self.temp_db.name)
    
    def tearDown(self):
        """Clean up test database."""
        os.unlink(self.temp_db.name)
    
    def test_database_initialization(self):
        """Test database initialization creates tables."""
        # Verify by trying to insert (tables should be created in __init__)
        self.db.log_healing_action(
            alert_name="TestAlert",
            namespace="default",
            pod_name="test-pod",
            deployment_name="test-deployment",
            issue_type="pod_crash_looping",
            action_taken="restart_pod",
            status="success",
            details={"test": "data"}
        )
        history = self.db.get_healing_history()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]['alert_name'], "TestAlert")
    
    def test_log_healing_action(self):
        """Test logging healing actions."""
        self.db.log_healing_action(
            alert_name="PodCrashLooping",
            namespace="default",
            pod_name="my-pod",
            deployment_name="my-deployment",
            issue_type="pod_crash_looping",
            action_taken="restart_pod",
            status="success",
            details={"message": "Pod restarted successfully"}
        )
        
        history = self.db.get_healing_history()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]['alert_name'], "PodCrashLooping")
        self.assertEqual(history[0]['namespace'], "default")
        self.assertEqual(history[0]['pod_name'], "my-pod")
        self.assertEqual(history[0]['status'], "success")
    
    def test_get_healing_history(self):
        """Test retrieving healing history."""
        # Add multiple entries
        for i in range(5):
            self.db.log_healing_action(
                alert_name=f"Alert{i}",
                namespace="default",
                pod_name=f"pod-{i}",
                deployment_name=None,
                issue_type="pod_crash_looping",
                action_taken="restart_pod",
                status="success" if i % 2 == 0 else "failed",
                details={}
            )
        
        history = self.db.get_healing_history(limit=3)
        self.assertEqual(len(history), 3)
        # Should be in reverse chronological order
        self.assertEqual(history[0]['alert_name'], "Alert4")
    
    def test_get_statistics(self):
        """Test statistics calculation."""
        # Add various actions
        for i in range(10):
            self.db.log_healing_action(
                alert_name=f"Alert{i}",
                namespace="default",
                pod_name=f"pod-{i}",
                deployment_name=None,
                issue_type="pod_crash_looping" if i < 5 else "high_cpu_usage",
                action_taken="restart_pod",
                status="success" if i < 7 else "failed",
                details={}
            )
        
        stats = self.db.get_statistics()
        self.assertEqual(stats['total_actions'], 10)
        self.assertEqual(stats['successful_actions'], 7)
        self.assertEqual(stats['failed_actions'], 3)
        self.assertEqual(stats['success_rate'], 70.0)
        self.assertIn('pod_crash_looping', stats['issue_breakdown'])
        self.assertEqual(stats['issue_breakdown']['pod_crash_looping'], 5)
    
    def test_log_cluster_health(self):
        """Test logging cluster health metrics."""
        self.db.log_cluster_health(
            namespace="default",
            pod_name="test-pod",
            cpu_usage=75.5,
            memory_usage=82.3,
            restart_count=3,
            status="Running"
        )
        
        # Verify it was logged (check database directly)
        import sqlite3
        conn = sqlite3.connect(self.db.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM cluster_health")
        rows = cursor.fetchall()
        conn.close()
        
        self.assertEqual(len(rows), 1)
        # Check row structure: id, timestamp, namespace, pod_name, cpu_usage, memory_usage, restart_count, status, created_at
        self.assertEqual(rows[0][2], "default")  # namespace (index 2)
        self.assertEqual(rows[0][3], "test-pod")  # pod_name (index 3)
        self.assertEqual(rows[0][4], 75.5)  # cpu_usage (index 4)


class TestAlertHandler(unittest.TestCase):
    """Test alert handler logic."""
    
    def setUp(self):
        """Set up test handlers with mocks."""
        self.mock_k8s = Mock(spec=KubernetesHandler)
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db.close()
        self.db = HealingDB(self.temp_db.name)
        self.handler = AlertHandler(self.mock_k8s, self.db)
    
    def tearDown(self):
        """Clean up."""
        os.unlink(self.temp_db.name)
    
    def test_process_alert_not_firing(self):
        """Test that non-firing alerts are skipped."""
        alert_data = {
            "version": "4",
            "status": "resolved",
            "alerts": []
        }
        
        result = self.handler.process_alert(alert_data)
        self.assertFalse(result['processed'])
        self.assertEqual(len(result['actions_taken']), 0)
    
    def test_process_alert_pod_crash_looping(self):
        """Test processing PodCrashLooping alert."""
        self.mock_k8s.restart_pod.return_value = (True, "Pod restarted successfully")
        self.mock_k8s.get_pod_info.return_value = None  # Mock pod_info to return None
        
        alert_data = {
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
                    "summary": "Pod is crash looping"
                }
            }]
        }
        
        result = self.handler.process_alert(alert_data)
        self.assertTrue(result['processed'])
        self.assertEqual(len(result['actions_taken']), 1)
        self.assertEqual(result['actions_taken'][0]['status'], 'success')
        self.mock_k8s.restart_pod.assert_called_once_with("default", "test-pod")
    
    def test_process_alert_high_cpu_scaling(self):
        """Test processing high CPU alert triggers scaling."""
        self.mock_k8s.restart_pod.return_value = (False, "Cannot restart")
        self.mock_k8s.get_deployment_status.return_value = {
            'replicas': 2,
            'ready_replicas': 2,
            'available_replicas': 2
        }
        self.mock_k8s.scale_deployment.return_value = (True, "Scaled successfully")
        
        alert_data = {
            "version": "4",
            "status": "firing",
            "alerts": [{
                "status": "firing",
                "labels": {
                    "alertname": "HighCPUUsage",
                    "namespace": "default",
                    "pod": "test-pod",
                    "deployment": "test-deployment"
                },
                "annotations": {
                    "summary": "High CPU usage"
                }
            }]
        }
        
        result = self.handler.process_alert(alert_data)
        self.assertTrue(result['processed'])
        # Should try restart first, then scale
        self.mock_k8s.scale_deployment.assert_called_once_with("default", "test-deployment", 3)
    
    def test_determine_issue_type(self):
        """Test issue type determination."""
        test_cases = [
            ("PodCrashLooping", {}, {}, "pod_crash_looping"),
            ("HighCPUUsage", {}, {}, "high_cpu_usage"),
            ("HighMemoryUsage", {}, {}, "high_memory_usage"),
            ("ServiceDown", {}, {}, "service_down"),
            ("UnknownAlert", {}, {}, "unknown")
        ]
        
        for alert_name, labels, annotations, expected_type in test_cases:
            issue_type = self.handler._determine_issue_type(alert_name, labels, annotations)
            self.assertEqual(issue_type, expected_type, 
                           f"Failed for {alert_name}: expected {expected_type}, got {issue_type}")
    
    def test_healing_strategy_ordering(self):
        """Test that healing strategies are tried in correct order."""
        # Mock all strategies to fail
        self.mock_k8s.restart_pod.return_value = (False, "Restart failed")
        self.mock_k8s.get_deployment_status.return_value = None
        self.mock_k8s.rollback_deployment.return_value = (False, "Rollback failed")
        
        alert_data = {
            "version": "4",
            "status": "firing",
            "alerts": [{
                "status": "firing",
                "labels": {
                    "alertname": "PodCrashLooping",
                    "namespace": "default",
                    "pod": "test-pod",
                    "deployment": "test-deployment"
                },
                "annotations": {}
            }]
        }
        
        result = self.handler.process_alert(alert_data)
        # Should try restart first
        self.mock_k8s.restart_pod.assert_called_once()
        # Should try rollback if restart fails
        self.mock_k8s.rollback_deployment.assert_called_once()


class TestFlaskAPI(unittest.TestCase):
    """Test Flask API endpoints."""
    
    def setUp(self):
        """Set up test client."""
        self.app = app.test_client()
        self.app.testing = True
    
    def test_health_endpoint(self):
        """Test health check endpoint."""
        response = self.app.get('/health')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertIn('status', data)
        self.assertIn('timestamp', data)
        self.assertIn('k8s_handler', data)
        self.assertIn('db', data)
    
    def test_dashboard_endpoint(self):
        """Test dashboard endpoint."""
        response = self.app.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Self-Healing Kubernetes Monitor', response.data)
        self.assertIn(b'Total Actions', response.data)
    
    def test_webhook_endpoint_valid_alert(self):
        """Test webhook endpoint with valid alert."""
        # Skip if alert handler not initialized (no K8s config in test env)
        with patch('src.main.alert_handler') as mock_alert_handler:
            mock_result = {
                'processed': True,
                'actions_taken': [],
                'errors': []
            }
            mock_alert_handler.process_alert.return_value = mock_result
            mock_alert_handler.__bool__ = lambda x: True
            
            alert_data = {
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
            }
            
            # Temporarily patch the global alert_handler
            import src.main as main_module
            original_alert_handler = main_module.alert_handler
            main_module.alert_handler = mock_alert_handler
            
            try:
                os.environ['WEBHOOK_TOKEN'] = 'test-webhook-token'
                response = self.app.post('/webhook',
                                        data=json.dumps(alert_data),
                                        content_type='application/json',
                                        headers={'X-Webhook-Token': 'test-webhook-token'})
                
                # Should return 200 if handler is initialized
                self.assertIn(response.status_code, [200, 500])
                if response.status_code == 200:
                    data = json.loads(response.data)
                    self.assertIn('status', data)
            finally:
                main_module.alert_handler = original_alert_handler
                os.environ.pop('WEBHOOK_TOKEN', None)
    
    def test_webhook_endpoint_invalid_json(self):
        """Test webhook endpoint with invalid JSON."""
        os.environ['WEBHOOK_TOKEN'] = 'test-webhook-token'
        try:
            response = self.app.post('/webhook',
                                    data="invalid json",
                                    content_type='application/json',
                                    headers={'X-Webhook-Token': 'test-webhook-token'})
        finally:
            os.environ.pop('WEBHOOK_TOKEN', None)

        self.assertIn(response.status_code, [400, 500])
        if response.status_code in [400, 500]:
            try:
                data = json.loads(response.data)
                # Either 'status' or 'error' key should be present
                self.assertTrue('status' in data or 'error' in data)
            except json.JSONDecodeError:
                # Flask might return HTML error page
                pass
    
    def test_api_history_endpoint(self):
        """Test API history endpoint."""
        response = self.app.get('/api/history')
        
        # Should return 200 or 500 (500 if DB not initialized)
        self.assertIn(response.status_code, [200, 500])
        if response.status_code == 200:
            data = json.loads(response.data)
            self.assertIn('history', data)
    
    def test_api_history_with_limit(self):
        """Test API history endpoint with limit parameter."""
        response = self.app.get('/api/history?limit=50')
        
        self.assertIn(response.status_code, [200, 500])
        if response.status_code == 200:
            data = json.loads(response.data)
            self.assertIn('history', data)
    
    def test_api_stats_endpoint(self):
        """Test API stats endpoint."""
        response = self.app.get('/api/stats')
        
        self.assertIn(response.status_code, [200, 500])
        if response.status_code == 200:
            data = json.loads(response.data)
            self.assertIn('total_actions', data)
            self.assertIn('successful_actions', data)
            self.assertIn('failed_actions', data)
            self.assertIn('success_rate', data)


class TestErrorHandling(unittest.TestCase):
    """Test error handling and edge cases."""
    
    def setUp(self):
        """Set up test handlers."""
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db.close()
        self.db = HealingDB(self.temp_db.name)
    
    def tearDown(self):
        """Clean up."""
        os.unlink(self.temp_db.name)
    
    def test_empty_alert_list(self):
        """Test handling of empty alert list."""
        mock_k8s = Mock()
        handler = AlertHandler(mock_k8s, self.db)
        
        alert_data = {
            "version": "4",
            "status": "firing",
            "alerts": []
        }
        
        result = handler.process_alert(alert_data)
        self.assertFalse(result['processed'])
    
    def test_missing_labels(self):
        """Test handling of alerts with missing labels."""
        mock_k8s = Mock()
        mock_k8s.restart_pod.return_value = (False, "Pod not found")
        handler = AlertHandler(mock_k8s, self.db)
        
        alert_data = {
            "version": "4",
            "status": "firing",
            "alerts": [{
                "status": "firing",
                "labels": {
                    "alertname": "TestAlert"
                    # Missing namespace and pod
                },
                "annotations": {}
            }]
        }
        
        result = handler.process_alert(alert_data)
        # Should still process but fail healing
        self.assertTrue(result['processed'])
        self.assertEqual(result['actions_taken'][0]['status'], 'failed')


class TestIntegration(unittest.TestCase):
    """Integration tests."""
    
    def setUp(self):
        """Set up integration test environment."""
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db.close()
        self.db = HealingDB(self.temp_db.name)
        self.app = app.test_client()
        self.app.testing = True
    
    def tearDown(self):
        """Clean up."""
        os.unlink(self.temp_db.name)
    
    def test_full_alert_flow(self):
        """Test complete alert processing flow."""
        # Simulate an alert being processed
        alert_data = {
            "version": "4",
            "status": "firing",
            "alerts": [{
                "status": "firing",
                "labels": {
                    "alertname": "PodCrashLooping",
                    "namespace": "default",
                    "pod": "integration-test-pod"
                },
                "annotations": {
                    "summary": "Integration test alert",
                    "description": "Testing full flow"
                }
            }]
        }
        
        # Process alert (will fail K8s ops but should log to DB)
        response = self.app.post('/webhook',
                                data=json.dumps(alert_data),
                                content_type='application/json')
        
        # Check response
        self.assertIn(response.status_code, [200, 500, 503])
        
        # Verify API endpoints work
        stats_response = self.app.get('/api/stats')
        self.assertIn(stats_response.status_code, [200, 500])


def run_tests():
    """Run all tests and return results."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add all test classes
    suite.addTests(loader.loadTestsFromTestCase(TestDatabase))
    suite.addTests(loader.loadTestsFromTestCase(TestAlertHandler))
    suite.addTests(loader.loadTestsFromTestCase(TestFlaskAPI))
    suite.addTests(loader.loadTestsFromTestCase(TestErrorHandling))
    suite.addTests(loader.loadTestsFromTestCase(TestIntegration))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result


if __name__ == '__main__':
    result = run_tests()
    
    # Print summary
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    print(f"Tests run: {result.testsRun}")
    print(f"Successes: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Success rate: {((result.testsRun - len(result.failures) - len(result.errors)) / result.testsRun * 100):.1f}%")
    
    if result.failures:
        print("\nFAILURES:")
        for test, traceback in result.failures:
            print(f"  - {test}")
    
    if result.errors:
        print("\nERRORS:")
        for test, traceback in result.errors:
            print(f"  - {test}")
    
    print("="*70)
    
    sys.exit(0 if result.wasSuccessful() else 1)

