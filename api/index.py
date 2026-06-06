from fastapi import FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List
import pandas as pd
import numpy as np
import os
import json

app = FastAPI()

# 1. Standard CORS Middleware configuration for direct routing
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["*"],
    max_age=1,
)

# 2. Global Preflight Interceptor for explicit edge execution
@app.options("/{rest_of_path:path}")
def preflight_handler(rest_of_path: str, response: Response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "*"
    response.headers["Access-Control-Expose-Headers"] = "*"
    response.headers["Access-Control-Max-Age"] = "1"
    response.status_code = status.HTTP_200_OK
    return response

class LatencyRequest(BaseModel):
    regions: List[str]
    threshold_ms: float

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(BASE_DIR, "q-vercel-latency.json")

if os.path.exists(DATA_PATH):
    with open(DATA_PATH, "r") as f:
        data = json.load(f)
    df = pd.DataFrame(data)
else:
    df = pd.DataFrame(columns=["region", "service", "latency_ms", "uptime_pct", "timestamp"])

@app.post("/api/metrics")
def get_metrics(payload: LatencyRequest, response: Response):
    # Inject core CORS header directly into the JSON response layout
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Expose-Headers"] = "*"
    
    requested_regions = [r.lower() for r in payload.regions]
    threshold = payload.threshold_ms
    response_data = {}
    
    for r in payload.regions:
        region_df = df[df['region'].str.lower() == r.lower()]
        if region_df.empty:
            response_data[r] = {
                "avg_latency": 0.0,
                "p95_latency": 0.0,
                "avg_uptime": 0.0,
                "breaches": 0
            }
            continue
            
        latencies = region_df['latency_ms']
        uptimes = region_df['uptime_pct']
        
        response_data[r] = {
            "avg_latency": round(float(latencies.mean()), 2),
            "p95_latency": round(float(np.percentile(latencies, 95)), 2),
            "avg_uptime": round(float(uptimes.mean()), 3),
            "breaches": int((latencies > threshold).sum())
        }
        
    return {"regions": response_data}