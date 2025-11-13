#!/usr/bin/env python3
"""
Test script to send a sample webhook alert to the self-healing monitor.
Usage: python test_webhook.py [url]
"""

import sys
import json
import requests

def send_test_alert(url="http://localhost:5000/webhook"):
    """Send a test alert to the webhook endpoint."""
    
    test_alert = {
        "version": "4",
        "groupKey": "test-group",
        "status": "firing",
        "receiver": "self-healing-webhook",
        "alerts": [
            {
                "status": "firing",
                "labels": {
                    "alertname": "PodCrashLooping",
                    "namespace": "default",
                    "pod": "test-pod-123",
                    "severity": "critical"
                },
                "annotations": {
                    "summary": "Test Pod is crash looping",
                    "description": "Pod test-pod-123 in namespace default has restarted 5 times in the last 5 minutes."
                },
                "startsAt": "2024-01-15T10:00:00Z",
                "endsAt": None,
                "generatorURL": "http://prometheus:9090/graph"
            }
        ]
    }
    
    try:
        print(f"Sending test alert to {url}...")
        response = requests.post(
            url,
            json=test_alert,
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
        
        if response.status_code == 200:
            print("✅ Test alert sent successfully!")
        else:
            print(f"❌ Error: {response.status_code}")
            
    except requests.exceptions.ConnectionError:
        print(f"❌ Error: Could not connect to {url}")
        print("Make sure the service is running and accessible.")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:5000/webhook"
    send_test_alert(url)

