import pytest
import json
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from main import app, get_redis

client = TestClient(app)

@pytest.fixture
def mock_redis():
    mock = AsyncMock()
    # Override get_redis dependency
    app.dependency_overrides[get_redis] = lambda: mock
    yield mock
    app.dependency_overrides.clear()

def test_submit_task_success(mock_redis):
    payload = {
        "task_type": "report_generation",
        "parameters": {
            "user_id": "uuid-123",
            "period": "monthly"
        }
    }
    
    response = client.post("/tasks", json=payload)
    
    assert response.status_code == 202
    data = response.json()
    assert "task_id" in data
    assert data["status"] == "PENDING"
    
    # Verify Redis calls
    mock_redis.hset.assert_called_once()
    mock_redis.rpush.assert_called_once()

def test_submit_task_invalid_input():
    # Missing parameters
    payload = {
        "task_type": "report_generation"
    }
    
    response = client.post("/tasks", json=payload)
    assert response.status_code == 422 # Validation error

def test_get_task_status_success(mock_redis):
    # Mock Redis return value for hgetall
    mock_redis.hgetall.return_value = {
        "status": "COMPLETED",
        "result": "Report generated successfully at /reports/monthly_uuid-123.pdf"
    }
    
    response = client.get("/tasks/test-task-id")
    
    assert response.status_code == 200
    data = response.json()
    assert data["task_id"] == "test-task-id"
    assert data["status"] == "COMPLETED"
    assert data["result"] == "Report generated successfully at /reports/monthly_uuid-123.pdf"
    
    mock_redis.hgetall.assert_called_once_with("task:test-task-id")

def test_get_task_status_not_found(mock_redis):
    # Mock Redis return value for hgetall
    mock_redis.hgetall.return_value = {}
    
    response = client.get("/tasks/nonexistent-id")
    
    assert response.status_code == 404
