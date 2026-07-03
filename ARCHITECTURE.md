# Architecture Overview

This document outlines the design decisions and architectural patterns used in the scalable asynchronous task processor.

## Decoupled Architecture

The system strictly adheres to the producer-consumer pattern.
- **Producer (API Service):** Built with FastAPI for high performance. Its sole responsibility is validating requests, creating task metadata, and enqueuing tasks. This ensures the API remains responsive (low latency) even under heavy load.
- **Consumer (Worker Service):** Built as a standalone Python process. It is entirely decoupled from the API, communicating solely through Redis.

## Message Broker: Redis

Redis was chosen as the message broker for its simplicity and blazing speed.

### Queue Implementation: Redis List
We opted for a simple **Redis List** (`LPUSH` / `BLPOP` pattern) over a Redis Stream for this implementation.
- **Why List?** It perfectly matches a single-consumer-group pattern (competing consumers). When a worker calls `BLPOP`, Redis atomically removes the item from the list and hands it to that specific worker. It guarantees that a task is picked up exactly once by an available worker. It is simpler to reason about than streams for basic work queueing.
- **Avoiding Busy-Waiting:** By using `BLPOP` (Blocking Left POP) with a timeout, the worker process suspends execution and waits for a task to arrive. This eliminates CPU wastage caused by constant polling (`LPOP` in a busy loop).

### State Management: Redis Hashes
Task metadata (status, parameters, results, errors) is stored in **Redis Hashes** (`HSET`, `HGETALL`).
- Each task has a unique key: `task:{task_id}`.
- Hashes allow for partial updates (e.g., updating just the `status` to `PROCESSING` without overwriting the entire JSON blob).

## Asynchronous Processing & Concurrency

The Worker service uses Python's `concurrent.futures.ThreadPoolExecutor` to manage concurrency.
- A single main thread handles polling Redis (`BLPOP`).
- When a task is received, it is submitted to the thread pool.
- The `max_workers` configuration parameter (default 4) strictly limits the number of concurrently executing tasks, preventing resource exhaustion on the worker node.
- *Note:* For heavily CPU-bound tasks, a `ProcessPoolExecutor` or Celery might be more appropriate to bypass Python's GIL, but for typical I/O-bound tasks (like generating a report, sending emails, API calls), a thread pool is highly efficient.

## Fault Tolerance & Error Handling

- **Try-Catch Blocks:** All task execution logic is wrapped in `try...except` to prevent a single failing task from crashing the worker process.
- **Retry Mechanism:** When a transient error occurs (simulated in our app by a random chance of failure), the task is not immediately marked as failed. Instead, its `retries` counter is incremented, and it is pushed back onto the `task_queue` (using `RPUSH`).
- **Dead-Letter / Final State:** Once a task exceeds its `MAX_RETRIES`, it is permanently marked as `FAILED` in the metadata hash, and the final error message is preserved for debugging.

## Graceful Shutdown

The worker handles OS signals (`SIGINT`, `SIGTERM`) to trigger a graceful shutdown.
- It sets a global flag (`is_shutting_down`).
- The main polling loop checks this flag. Once set, it stops fetching new tasks.
- The `ThreadPoolExecutor` context manager automatically waits for all currently running threads (active tasks) to complete before terminating the process, preventing "lost work" in the middle of execution.
