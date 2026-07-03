import os
import uuid
import json
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import redis.asyncio as redis

app = FastAPI(title="Task Processor API")

# Configuration from environment variables
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
TASK_QUEUE_NAME = os.getenv("TASK_QUEUE_NAME", "task_queue")

# Redis connection pool
redis_pool = None

@app.on_event("startup")
async def startup_event():
    global redis_pool
    redis_pool = redis.ConnectionPool(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)

@app.on_event("shutdown")
async def shutdown_event():
    global redis_pool
    if redis_pool:
        await redis_pool.disconnect()

def get_redis():
    return redis.Redis(connection_pool=redis_pool)

class TaskRequest(BaseModel):
    task_type: str
    parameters: dict

class TaskResponse(BaseModel):
    task_id: str
    status: str

@app.post("/tasks", status_code=202, response_model=TaskResponse)
async def submit_task(task_request: TaskRequest):
    task_id = str(uuid.uuid4())
    redis_client = get_redis()
    
    task_metadata = {
        "status": "PENDING",
        "task_type": task_request.task_type,
        "parameters": json.dumps(task_request.parameters)
    }
    
    task_payload = {
        "task_id": task_id,
        "task_type": task_request.task_type,
        "parameters": task_request.parameters
    }
    
    # Store metadata first to avoid race condition where worker processes before metadata exists
    await redis_client.hset(f"task:{task_id}", mapping=task_metadata)
    
    # Push to queue
    await redis_client.rpush(TASK_QUEUE_NAME, json.dumps(task_payload))
    
    return {"task_id": task_id, "status": "PENDING"}

@app.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    redis_client = get_redis()
    
    task_data = await redis_client.hgetall(f"task:{task_id}")
    if not task_data:
        raise HTTPException(status_code=404, detail="Task not found")
        
    response = {
        "task_id": task_id,
        "status": task_data.get("status")
    }
    
    if "result" in task_data:
        response["result"] = task_data["result"]
    
    if "error_message" in task_data:
        response["error_message"] = task_data["error_message"]
        
    return response
