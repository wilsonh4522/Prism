import os
import httpx
import time

from fastapi import FastAPI, HTTPException
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("POLYGON_API_KEY")

app = FastAPI()

@app.get("/add/{a},{b}")
def add(a: int, b: int):
    return {"message": a + b}

def fetch_check(url: str, detail):
    response = httpx.get(url)
    data = response.json()
    if(data["status"] != "OK"):
        raise HTTPException(404, detail)
    return data

@app.get("/ticker/{ticker}")
def get_ticker(ticker: str):
    url = f"https://api.massive.com/v3/reference/tickers/{ticker}?apiKey={API_KEY}"
    return fetch_check(url, f"{ticker} not found")
    
@app.get("/ticker/{ticker}/price")
def get_price(ticker: str):
    url = f"https://api.massive.com/v2/aggs/ticker/{ticker}/prev?apiKey={API_KEY}"
    data = fetch_check(url, f"{ticker} not found")
    if(data["resultsCount"] == 0):
        detail = f"{ticker} not found"
        raise HTTPException(404, detail)
    return data

@app.get("/ticker/{ticker}/news")
def get_news(ticker: str):
    url = f"https://api.massive.com/v2/reference/news?ticker={ticker}&apiKey={API_KEY}"
    data = fetch_check(url, f"no news found for {ticker}")
    if(len(data["results"]) == 0):
        detail = f"no news found for {ticker}"
        raise HTTPException(404, detail) 
    return data

@app.get("/ticker/{ticker}/overview")
def get_overview(ticker: str):
    start = time.perf_counter()
    ticker_info = get_ticker(ticker)
    price = get_price(ticker)
    news = get_news(ticker)
    end = time.perf_counter()
    return {"Info" : ticker_info, "Price" : price, "News" : news, "Seconds" : end - start}
