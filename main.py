import os
import httpx
import time
import asyncio
import anthropic
import openai
import asyncpg
import random

from fastapi import FastAPI, HTTPException
from dotenv import load_dotenv
from google import genai
from contextlib import asynccontextmanager

load_dotenv()
POLYGON_API_KEY = os.getenv("POLYGON_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
OPENAI_API_KEY = os.getenv("OPEN_API_KEY")
DATABASE_URL = os.getenv("DATABASE_URL")
USE_MOCKS = os.getenv("USE_MOCKS")

@asynccontextmanager
async def lifespan(app):
    app.state.pool = await asyncpg.create_pool(DATABASE_URL)
    yield
    await app.state.pool.close()

app = FastAPI(lifespan=lifespan)

@app.get("/add/{a},{b}")
def add(a: int, b: int):
    return {"message": a + b}

async def fetch_check(url: str, detail):
    if USE_MOCKS:
        await asyncio.sleep(random.uniform(0.05, 0.3))

        if "/prev" in url:   # price endpoint
            return {
                "status": "OK",
                "resultsCount": 1,
                "results": [{"o": 100.0, "h": 105.0, "l": 98.0,
                             "c": round(random.uniform(50, 500), 2), "v": 1000000}],
            }

        if "news" in url:    # news endpoint
            return {
                "status": "OK",
                "results": [{"title": "Mock headline",
                             "published_utc": "2026-12-25T00:00:00Z",
                             "description": "Mock news article."}],
            }

        # otherwise: ticker details endpoint
        return {
            "status": "OK",
            "results": {"ticker": "MOCK", "name": "Mock Company", "market_cap": 1000000000},
        }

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

This report is for educational purposes only and is not financial advice. Do not add a disclaimer at the end.

Rating definitions (over the next 3 months, relative to the S&P 500):
- Buy: you expect it to outperform.
- Hold: you expect it to perform roughly in line.
- Sell: you expect it to underperform.

End with exactly these three lines and nothing after them:
RATING: <Buy, Hold, or Sell>
SCORE: <an integer from -5 (strong underperform) to 5 (strong outperform)>
CONFIDENCE: <Low, Medium, or High>
"""

SUMMARY_TEMPLATE = """You are a neutral research editor. Three AI analysts (Gemini, Claude, and GPT) each wrote an independent report on {ticker}. Combine them into one balanced summary. Do not favor any analyst, including one that shares your name.

GEMINI REPORT:
{gemini}

CLAUDE REPORT:
{claude}

GPT REPORT:
{gpt}

Write a summary under 400 words with these sections:
1. Where they agree: the strongest shared points.
2. Where they disagree: present each view fairly without picking a winner.
3. Factual concerns: note any claims that conflict between reports or look questionable.
4. Ratings: list each analyst's RATING, SCORE, and CONFIDENCE.

This summary is for educational purposes only and is not financial advice. Do not add a disclaimer at the end.

End with exactly these three lines and nothing after them:
CONSENSUS RATING: <Buy, Hold, or Sell>
AVERAGE SCORE: <the average of the three scores, one decimal place>
AGREEMENT: <High, Medium, or Low>
"""

def build_prompt(ticker, data):
    return PROMPT_TEMPLATE.format(ticker=ticker, data=data)

def build_summary_prompt(ticker, gemini, claude, gpt):
    return SUMMARY_TEMPLATE.format(ticker = ticker, gemini=gemini, claude=claude, gpt=gpt)

async def analyze_with_gemini(prompt):
    if USE_MOCKS:
        await asyncio.sleep(random.uniform(3, 8))
        rating = random.choice(["Buy", "Hold", "Sell"])
        score = random.randint(-5, 5)
        confidence = random.choice(["Low", "Medium", "High"])
        return f"""Mock Gemini report for testing.

RATING: {rating}
SCORE: {score}
CONFIDENCE: {confidence}"""

    async with genai.Client(api_key=GEMINI_API_KEY).aio as client:
        response = await client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )
        return response.text

async def analyze_with_claude(prompt):
    if USE_MOCKS:
        await asyncio.sleep(random.uniform(3, 8))
        rating = random.choice(["Buy", "Hold", "Sell"])
        score = random.randint(-5, 5)
        confidence = random.choice(["Low", "Medium", "High"])
        return f"""Mock Claude report for testing.

RATING: {rating}
SCORE: {score}
CONFIDENCE: {confidence}"""
    async with anthropic.AsyncAnthropic(api_key=ANTHROPIC_API_KEY) as client:
        response = await client.messages.create(
            model="claude-haiku-5-5",
            max_tokens=6000,
            messages=[{"role" : "user", "content" : prompt}]
        )
        for block in response.content:
            if block.type == "text":
                return block.text

async def analyze_with_gpt(prompt):
    if USE_MOCKS:
        await asyncio.sleep(random.uniform(3, 8))
        rating = random.choice(["Buy", "Hold", "Sell"])
        score = random.randint(-5, 5)
        confidence = random.choice(["Low", "Medium", "High"])
        return f"""Mock GPT report for testing.

RATING: {rating}
SCORE: {score}
CONFIDENCE: {confidence}"""
    async with openai.AsyncOpenAI(api_key=OPENAI_API_KEY) as client:
        response = await client.responses.create(
            model="gpt-6.2-sol",
            input=prompt
        )
        return response.output_text

@app.get("/ticker/{ticker}/analysis")
async def analysis(ticker: str):
    ticker = ticker.upper()
    saved = await find_recent_analysis(ticker)
    if saved is not None:
        saved_reports = await get_saved_reports(saved["id"])
        result = {}
        for r in saved_reports:
            result[r["model"]] = r["report"]
        result["summary"] = saved["summary"]
        return result

    data = await get_overview(ticker)
    current_price = data["Price"]["results"][0]["c"]
    spy_data = await get_price("SPY")
    spy_price = spy_data["results"][0]["c"]
    prompt = build_prompt(ticker, data)
    gemini, claude, gpt = await asyncio.gather(analyze_with_gemini(prompt), analyze_with_claude(prompt),  analyze_with_gpt(prompt))
    summary_prompt =  build_summary_prompt(ticker, gemini, claude, gpt)
    claude_summary = await analyze_with_claude(summary_prompt)
    await save_analysis(ticker, current_price, spy_price, claude_summary, {"gpt" : gpt, "claude" : claude, "gemini" : gemini})
    return {"gpt" : gpt, "claude" : claude, "gemini" : gemini, "summary" : claude_summary}

def parse_verdict(text):
    rating = None
    score = None
    confidence = None
    for line in text.splitlines():
        if line.startswith("RATING:"):
            rating = line.split(":")[1].strip()
        elif line.startswith("SCORE:"):
            score = int(line.split(":")[1].strip())
        elif line.startswith("CONFIDENCE:"):
            confidence = line.split(":")[1].strip()
    return {"rating" : rating, "score" : score, "confidence" : confidence}

async def find_recent_analysis(ticker):
    recent_sql = """
        SELECT id, summary
        FROM analyses
        WHERE created_at > now() - INTERVAL '1 day' AND ticker = $1
        ORDER BY created_at DESC
        LIMIT 1;
    """

    async with app.state.pool.acquire() as conn:
        analysis_and_id = await conn.fetchrow(recent_sql, ticker)
    return analysis_and_id

async def get_saved_reports(id):
    reports_sql = """
        SELECT model, report
        FROM reports
        WHERE analysis_id = $1
    """

    async with app.state.pool.acquire() as conn:
        report = await conn.fetch(reports_sql, id)
    return report

async def save_analysis(ticker, price, spy_price, summary, reports):
    analysis_sql = """
        INSERT INTO analyses (ticker, price, spy_price, summary)
        VALUES ($1, $2, $3, $4)
        RETURNING id;
    """
    reports_sql = """
        INSERT INTO reports (analysis_id, model, rating, score, confidence, report)
        VALUES ($1, $2, $3, $4, $5, $6)
    """

    async with app.state.pool.acquire() as conn:
        async with conn.transaction():
            analysis_id = await conn.fetchval(analysis_sql, ticker, price, spy_price, summary)

            for model, text in reports.items():
                verdict = parse_verdict(text)
                await conn.execute(reports_sql, analysis_id, model, verdict["rating"], verdict["score"], verdict["confidence"], text)
