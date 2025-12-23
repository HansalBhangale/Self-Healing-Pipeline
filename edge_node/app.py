from fastapi import FastAPI, Response, status, HTTPException
import asyncio
import time
import os
import random
import psutil
from datetime import datetime

app = FastAPI()

# --- CONFIGURATION ---
MAX_CONCURRENT_REQUESTS = 10  # Hard limit on concurrent requests
MAX_MEMORY_MB = 100  # Simulated memory limit
MAX_CPU_PERCENT = 80  # CPU threshold before degradation
TOWER_NAME = os.getenv("TOWER_NAME", "Unknown_Tower")

# AI Control Variable: 0.0 (Allow All) to 1.0 (Drop All)
current_throttle_level = 0.0 

# Semaphore to enforce concurrency limit (THIS IS THE KEY FIX!)
request_semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)

# Simulated resource usage
simulated_memory_mb = 0
request_count = 0
error_count = 0
start_time = datetime.now()

@app.post("/set_throttle")
async def set_throttle(level: float):
    """AI Agent calls this to control traffic"""
    global current_throttle_level
    current_throttle_level = max(0.0, min(1.0, level))
    print(f"🤖 [AI ACTION] {TOWER_NAME} Throttle set to {current_throttle_level * 100:.1f}%")
    return {"tower": TOWER_NAME, "throttle": current_throttle_level}

@app.get("/process")
async def process_request(response: Response):
    """Main endpoint that simulates a real service with realistic failures"""
    global simulated_memory_mb, request_count, error_count
    
    request_count += 1
    
    # 1. AI THROTTLING CHECK (Soft throttle - returns 429)
    if random.random() < current_throttle_level:
        error_count += 1
        response.status_code = status.HTTP_429_TOO_MANY_REQUESTS
        print(f"🛑 [{TOWER_NAME}] Request throttled by AI")
        return {"status": "dropped_by_ai", "tower": TOWER_NAME, "reason": "ai_throttle"}

    # 2. TRY TO ACQUIRE SEMAPHORE (Hard limit - this is where crashes happen!)
    if request_semaphore.locked() and request_semaphore._value == 0:
        # Server is at max capacity - REJECT IMMEDIATELY
        error_count += 1
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        print(f"💥 [{TOWER_NAME}] OVERLOAD! Max concurrent requests reached ({MAX_CONCURRENT_REQUESTS})")
        return {
            "status": "OVERLOAD_CRASH", 
            "tower": TOWER_NAME,
            "reason": "max_concurrent_requests_exceeded",
            "max_capacity": MAX_CONCURRENT_REQUESTS
        }
    
    # 3. ACQUIRE SEMAPHORE AND PROCESS
    async with request_semaphore:
        current_load = MAX_CONCURRENT_REQUESTS - request_semaphore._value
        
        # Simulate memory consumption per request
        memory_per_request = random.uniform(5, 15)
        simulated_memory_mb += memory_per_request
        
        try:
            # 4. MEMORY EXHAUSTION CHECK
            if simulated_memory_mb > MAX_MEMORY_MB:
                error_count += 1
                response.status_code = status.HTTP_507_INSUFFICIENT_STORAGE
                print(f"🧠 [{TOWER_NAME}] OUT OF MEMORY! ({simulated_memory_mb:.1f}MB / {MAX_MEMORY_MB}MB)")
                return {
                    "status": "OUT_OF_MEMORY",
                    "tower": TOWER_NAME,
                    "memory_used": simulated_memory_mb,
                    "memory_limit": MAX_MEMORY_MB
                }
            
            # 5. CPU OVERLOAD SIMULATION
            # As load increases, processing time increases exponentially
            base_latency = 0.1
            load_factor = (current_load / MAX_CONCURRENT_REQUESTS) ** 2
            processing_time = base_latency + (load_factor * 0.5)
            
            # Add random spikes (simulates DB queries, external API calls)
            if random.random() < 0.2:  # 20% chance of slow operation
                processing_time += random.uniform(0.3, 0.8)
            
            # Simulate processing
            await asyncio.sleep(processing_time)
            
            # 6. RANDOM INTERNAL ERRORS (simulates bugs, DB timeouts, etc.)
            if random.random() < 0.05:  # 5% random failure rate
                error_count += 1
                response.status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
                print(f"⚠️ [{TOWER_NAME}] Random internal error")
                return {
                    "status": "INTERNAL_ERROR",
                    "tower": TOWER_NAME,
                    "reason": "database_timeout"
                }
            
            # 7. SUCCESS!
            print(f"✅ [{TOWER_NAME}] Request processed (load: {current_load}/{MAX_CONCURRENT_REQUESTS}, latency: {processing_time:.3f}s)")
            return {
                "status": "success",
                "latency": processing_time,
                "tower": TOWER_NAME,
                "load": current_load,
                "memory_mb": simulated_memory_mb
            }
            
        finally:
            # Cleanup: Release memory after processing
            simulated_memory_mb = max(0, simulated_memory_mb - memory_per_request)
            # Memory leak simulation - 10% of memory isn't freed
            if random.random() < 0.1:
                simulated_memory_mb += memory_per_request * 0.1

@app.get("/health")
def health():
    """Health check endpoint for monitoring"""
    current_load = MAX_CONCURRENT_REQUESTS - request_semaphore._value
    uptime = (datetime.now() - start_time).total_seconds()
    
    # Determine health status
    if current_load >= MAX_CONCURRENT_REQUESTS * 0.9:
        health_status = "CRITICAL"
    elif simulated_memory_mb > MAX_MEMORY_MB * 0.8:
        health_status = "DEGRADED"
    elif current_load > MAX_CONCURRENT_REQUESTS * 0.6:
        health_status = "WARNING"
    else:
        health_status = "HEALTHY"
    
    return {
        "tower": TOWER_NAME,
        "status": health_status,
        "current_load": current_load,
        "max_load": MAX_CONCURRENT_REQUESTS,
        "memory_mb": round(simulated_memory_mb, 2),
        "memory_limit_mb": MAX_MEMORY_MB,
        "throttle_level": current_throttle_level,
        "total_requests": request_count,
        "total_errors": error_count,
        "error_rate": round(error_count / max(request_count, 1) * 100, 2),
        "uptime_seconds": round(uptime, 2)
    }

@app.get("/metrics")
def metrics():
    """Detailed metrics for the AI agent to observe"""
    current_load = MAX_CONCURRENT_REQUESTS - request_semaphore._value
    
    return {
        "tower": TOWER_NAME,
        "concurrent_requests": current_load,
        "memory_usage_mb": round(simulated_memory_mb, 2),
        "memory_utilization_percent": round((simulated_memory_mb / MAX_MEMORY_MB) * 100, 2),
        "capacity_utilization_percent": round((current_load / MAX_CONCURRENT_REQUESTS) * 100, 2),
        "throttle_level": current_throttle_level,
        "total_requests": request_count,
        "total_errors": error_count,
        "success_rate": round((1 - error_count / max(request_count, 1)) * 100, 2)
    }

@app.post("/reset")
def reset_metrics():
    """Reset all metrics (useful for testing)"""
    global request_count, error_count, simulated_memory_mb, start_time
    request_count = 0
    error_count = 0
    simulated_memory_mb = 0
    start_time = datetime.now()
    return {"status": "metrics_reset", "tower": TOWER_NAME}