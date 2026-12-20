import os
import httpx

from fastapi import FastAPI, HTTPException
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("POLYGON_API_KEY")

app = FastAPI()

@app.get("/add/{a},{b}")
def add(a: int, b: int):
    return {"message": a + b}

@app.get("/ticker/{ticker}")
def get_ticker(ticker: str):
    url = f"https://api.massive.com/v3/reference/tickers/{ticker}?apiKey={API_KEY}"
    response = httpx.get(url)
    data = response.json()
    if(data["status"] != "OK"):
        detail = f"{ticker} not found"
        raise HTTPException(404, detail)
    return data
    