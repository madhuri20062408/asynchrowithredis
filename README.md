# Asynchronous Task Processor

A robust and fault-tolerant background task processing system built with FastAPI, Python (ThreadPoolExecutor), and Redis.

## System Components

- **API Service (FastAPI):** A lightweight producer that accepts tasks via REST endpoints and enqueues them into Redis.
- **Worker Service (Python):** A multi-threaded consumer that continuously polls Redis for tasks and processes them concurrently.
- **Redis:** The core message broker and state management store.

## Features

- Asynchronous task processing using Redis Lists.
- Concurrency management with ThreadPoolExecutor.
- Robust state tracking (PENDING, PROCESSING, COMPLETED, FAILED).
- Automatic retries for transient failures with configurable limits.
- Graceful shutdown of workers to prevent data loss.

## Prerequisites

- Docker and Docker Compose

## Setup Instructions

1.  **Clone the repository** (if not already done).
2.  **Configure environment variables:**
    Copy the sample environment file to `.env`:
    ```bash
    cp .env.example .env
    ```
3.  **Start the services using Docker Compose:**
    ```bash
    docker-compose up --build -d
    ```
    This will start the API service (port 8000), the Worker service, and a Redis instance.

## API Documentation

### 1. Submit a Task

**Endpoint:** `POST /tasks`

**Request Body (JSON):**
```json
{
  "task_type": "report_generation",
  "parameters": {
    "user_id": "uuid-123",
    "period": "monthly"
  }
}
```

**Response (202 Accepted):**
```json
{
  "task_id": "ab83a48e-...",
  "status": "PENDING"
}
```

### 2. Check Task Status

**Endpoint:** `GET /tasks/{task_id}`

**Response - Completed (200 OK):**
```json
{
  "task_id": "ab83a48e-...",
  "status": "COMPLETED",
  "result": "Task report_generation completed successfully..."
}
```

**Response - Failed (200 OK):**
```json
{
  "task_id": "ab83a48e-...",
  "status": "FAILED",
  "error_message": "Simulated processing error"
}
```

**Response - Not Found (404 Not Found):**
```json
{
  "detail": "Task not found"
}
```

## Testing

To run the unit tests, you can use `pytest` within the containers.

**Test API Service:**
```bash
docker-compose exec api pytest tests/
```

**Test Worker Service:**
```bash
docker-compose exec worker pytest tests/
```

**Run Integration Tests (locally):**
Make sure `httpx` and `pytest` are installed locally, then run:
```bash
pytest integration_tests/
```

