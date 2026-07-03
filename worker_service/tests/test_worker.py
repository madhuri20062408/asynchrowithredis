import pytest
import json
from unittest.mock import MagicMock, patch
from worker import process_task

@pytest.fixture
def mock_redis():
    return MagicMock()

def test_process_task_success(mock_redis):
    task_payload = {
        "task_id": "test-id-123",
        "task_type": "report_generation",
        "parameters": {"user_id": "user1"}
    }
    
    # Mock random to avoid simulated failures
    with patch("worker.random.random", return_value=0.9):
        # Mock time.sleep to run fast
        with patch("worker.time.sleep", return_value=None):
            process_task(json.dumps(task_payload), mock_redis)
            
    # Verify status updated to PROCESSING
    mock_redis.hset.assert_any_call("task:test-id-123", "status", "PROCESSING")
    
    # Verify status updated to COMPLETED with result
    expected_result = "Task report_generation completed successfully with params {'user_id': 'user1'}"
    mock_redis.hset.assert_called_with("task:test-id-123", mapping={
        "status": "COMPLETED",
        "result": expected_result
    })

def test_process_task_failure_and_retry(mock_redis):
    task_payload = {
        "task_id": "test-id-123",
        "task_type": "report_generation",
        "parameters": {"user_id": "user1"},
        "retries": 0
    }
    
    # Mock random to force failure
    with patch("worker.random.random", return_value=0.1):
        with patch("worker.time.sleep", return_value=None):
            process_task(json.dumps(task_payload), mock_redis)
            
    # Verify status updated to PROCESSING
    mock_redis.hset.assert_called_once_with("task:test-id-123", "status", "PROCESSING")
    
    # Verify task was re-enqueued (rpush called)
    mock_redis.rpush.assert_called_once()
    
    # Extract pushed payload to verify retry count
    args, _ = mock_redis.rpush.call_args
    pushed_payload = json.loads(args[1])
    assert pushed_payload["retries"] == 1

def test_process_task_max_retries_exceeded(mock_redis):
    task_payload = {
        "task_id": "test-id-123",
        "task_type": "report_generation",
        "parameters": {"user_id": "user1"},
        "retries": 3 # MAX_RETRIES is 3
    }
    
    # Mock random to force failure
    with patch("worker.random.random", return_value=0.1):
        with patch("worker.time.sleep", return_value=None):
            process_task(json.dumps(task_payload), mock_redis)
            
    # Verify task was NOT re-enqueued
    mock_redis.rpush.assert_not_called()
    
    # Verify status updated to FAILED
    mock_redis.hset.assert_called_with("task:test-id-123", mapping={
        "status": "FAILED",
        "error_message": "Simulated processing error"
    })
