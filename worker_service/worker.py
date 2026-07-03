import os
import json
import time
import random
import logging
import signal
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
import redis

# Configuration
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
TASK_QUEUE_NAME = os.getenv("TASK_QUEUE_NAME", "task_queue")
WORKER_CONCURRENCY = int(os.getenv("WORKER_CONCURRENCY", 4))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", 3))

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("worker")

# Global flag for graceful shutdown
is_shutting_down = False

def handle_shutdown_signal(signum, frame):
    global is_shutting_down
    logger.info("Received shutdown signal. Initiating graceful shutdown...")
    is_shutting_down = True

# Register signal handlers
signal.signal(signal.SIGINT, handle_shutdown_signal)
signal.signal(signal.SIGTERM, handle_shutdown_signal)

def get_redis_client():
    return redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)

def process_task(task_payload_str, redis_client):
    try:
        task_payload = json.loads(task_payload_str)
        task_id = task_payload['task_id']
        task_type = task_payload['task_type']
        params = task_payload['parameters']
        retries = task_payload.get('retries', 0)
        
        logger.info(f"Processing task {task_id} of type {task_type}")
        
        # Update status to PROCESSING
        redis_client.hset(f"task:{task_id}", "status", "PROCESSING")
        
        # Simulate long-running operation
        time.sleep(2)  # Simulate work
        
        # Simulate occasional failure
        if random.random() < 0.2:
            raise ValueError("Simulated processing error")
            
        # Success logic
        result = f"Task {task_type} completed successfully with params {params}"
        
        # Update status to COMPLETED
        redis_client.hset(f"task:{task_id}", mapping={
            "status": "COMPLETED",
            "result": result
        })
        logger.info(f"Task {task_id} COMPLETED.")
        
    except Exception as e:
        logger.error(f"Error processing task {task_id}: {str(e)}")
        if retries < MAX_RETRIES:
            logger.info(f"Retrying task {task_id} (Attempt {retries + 1}/{MAX_RETRIES})")
            task_payload['retries'] = retries + 1
            # Re-enqueue
            redis_client.rpush(TASK_QUEUE_NAME, json.dumps(task_payload))
        else:
            logger.error(f"Task {task_id} FAILED after {MAX_RETRIES} retries.")
            redis_client.hset(f"task:{task_id}", mapping={
                "status": "FAILED",
                "error_message": str(e)
            })

def main():
    logger.info(f"Starting worker with concurrency {WORKER_CONCURRENCY}")
    redis_client = get_redis_client()
    
    # Wait for Redis to be ready
    while True:
        try:
            redis_client.ping()
            logger.info("Connected to Redis.")
            break
        except redis.ConnectionError:
            logger.warning("Waiting for Redis...")
            time.sleep(2)
            
    with ThreadPoolExecutor(max_workers=WORKER_CONCURRENCY) as executor:
        futures = set()
        
        while not is_shutting_down:
            # Clean up completed futures
            done_futures = {f for f in futures if f.done()}
            futures.difference_update(done_futures)
            
            # If we are at capacity, wait for a task to complete
            if len(futures) >= WORKER_CONCURRENCY:
                time.sleep(0.1)
                continue
                
            try:
                # Use BLPOP to block until an item is available
                # Timeout of 1 second so we can periodically check the shutdown flag
                result = redis_client.blpop(TASK_QUEUE_NAME, timeout=1)
                
                if result:
                    _, task_payload_str = result
                    future = executor.submit(process_task, task_payload_str, redis_client)
                    futures.add(future)
            except redis.ConnectionError:
                logger.error("Lost connection to Redis. Retrying...")
                time.sleep(2)
            except Exception as e:
                logger.error(f"Unexpected error in main loop: {e}")
                
        logger.info("Shutting down... waiting for running tasks to complete.")
        # Context manager for ThreadPoolExecutor automatically waits for all futures to complete
        
    logger.info("Worker stopped cleanly.")

if __name__ == "__main__":
    main()
