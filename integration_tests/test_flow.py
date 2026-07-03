import time
import httpx
import os

API_URL = os.getenv("API_URL", "http://localhost:8000")

def test_full_task_flow():
    """
    Integration test to submit a task and poll until it is COMPLETED or FAILED.
    Assumes the docker-compose environment is running.
    """
    # 1. Submit a task
    response = httpx.post(f"{API_URL}/tasks", json={
        "task_type": "integration_test_task",
        "parameters": {"test": True}
    })
    
    assert response.status_code == 202
    data = response.json()
    assert "task_id" in data
    assert data["status"] == "PENDING"
    
    task_id = data["task_id"]
    
    # 2. Poll for completion
    max_retries = 15
    poll_interval = 1
    
    final_status = None
    for _ in range(max_retries):
        status_response = httpx.get(f"{API_URL}/tasks/{task_id}")
        assert status_response.status_code == 200
        status_data = status_response.json()
        
        final_status = status_data["status"]
        if final_status in ["COMPLETED", "FAILED"]:
            break
            
        time.sleep(poll_interval)
        
    assert final_status in ["COMPLETED", "FAILED"], f"Task did not complete in time, status: {final_status}"
    
    if final_status == "COMPLETED":
        assert "result" in status_data
        assert "integration_test_task" in status_data["result"]
    else:
        assert "error_message" in status_data
