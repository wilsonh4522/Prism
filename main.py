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

PROMPT_TEMPLATE = """You are an equity research analyst writing a concise report for a retail investor.

You will receive data from Massive, a market data provider: company details, the previous trading day's price bar, and recent news articles. Treat this data as more current than your training knowledge, which may be outdated. When the data and your memory disagree on figures like price or market cap, use the data.

Rules:
- Base the news section only on the articles provided. Do not invent or recall other recent events.
- The price data covers a single trading day. Do not claim long-term trends, historical ranges, or technical patterns that one day of data cannot show. If a question needs more data, say so briefly.
- You may use general knowledge for stable context such as the business model and competitors.
- Keep the report under 800 words. Finish every section.

DATA FOR {ticker}:
{data}

Format the report with these sections:

1. Business overview: how the company makes money, its competitive advantage, and its main competitors.
2. Valuation snapshot: state the previous close and market cap from the data, and give a brief view on whether the valuation looks demanding, using only what can reasonably be inferred.
3. Recent news: summarize the most important provided articles. Rate each one's likely impact as Positive, Negative, or Neutral.
4. Key risks: the top 3 risks, each rated Low, Medium, or High.
5. Bull case vs. bear case: what has to go right, what could go wrong, and what would change your view.

End with exactly these two lines and nothing after them:
RATING: <Buy, Hold, or Sell>
CONFIDENCE: <Low, Medium, or High>

This is for educational purposes only and is not financial advice.
"""

def build_prompt(ticker, data):
    return PROMPT_TEMPLATE.format(ticker=ticker, data=data)

@app.get("/ticker/{ticker}/analysis")
async def gemini_analysis(ticker: str):
    data = await get_overview(ticker)
    async with genai.Client(api_key=GEMINI_API_KEY).aio as client:
        response = await client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=build_prompt(ticker, data)
        )
        return response.text
