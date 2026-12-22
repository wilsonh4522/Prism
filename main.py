import os
import httpx
import time
import asyncio

from fastapi import FastAPI, HTTPException
from dotenv import load_dotenv
from google import genai

load_dotenv()
POLYGON_API_KEY = os.getenv("POLYGON_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

app = FastAPI()

@app.get("/add/{a},{b}")
def add(a: int, b: int):
    return {"message": a + b}

async def fetch_check(url: str, detail):
    async with httpx.AsyncClient() as client:
        response = await client.get(url)
    data = response.json()
    if(data["status"] != "OK"):
        raise HTTPException(404, detail)
    return data

@app.get("/ticker/{ticker}")
async def get_ticker(ticker: str):
    url = f"https://api.massive.com/v3/reference/tickers/{ticker}?apiKey={POLYGON_API_KEY}"
    return await fetch_check(url, f"{ticker} not found")
    
@app.get("/ticker/{ticker}/price")
async def get_price(ticker: str):
    url = f"https://api.massive.com/v2/aggs/ticker/{ticker}/prev?apiKey={POLYGON_API_KEY}"
    data = await fetch_check(url, f"{ticker} not found")
    if(data["resultsCount"] == 0):
        detail = f"{ticker} not found"
        raise HTTPException(404, detail)
    return data

@app.get("/ticker/{ticker}/news")
async def get_news(ticker: str):
    url = f"https://api.massive.com/v2/reference/news?ticker={ticker}&apiKey={POLYGON_API_KEY}"
    data = await fetch_check(url, f"no news found for {ticker}")
    if(len(data["results"]) == 0):
        detail = f"no news found for {ticker}"
        raise HTTPException(404, detail) 
    return data

@app.get("/ticker/{ticker}/overview")
async def get_overview(ticker: str):
    start = time.perf_counter()
    ticker_info, price, news = await asyncio.gather(get_ticker(ticker), get_price(ticker), get_news(ticker))
    end = time.perf_counter()
    return {"Info" : ticker_info, "Price" : price, "News" : news, "Seconds" : end - start}
