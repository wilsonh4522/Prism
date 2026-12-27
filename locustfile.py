import random
from locust import HttpUser, task, between

TICKERS = ["AAPL", "NVDA", "MSFT", "TSLA", "AMZN"]

class PrismUser(HttpUser):
    wait_time = between(1, 3)

    @task
    def analysis(self):
        ticker = random.choice(TICKERS)
        self.client.get(f"/ticker/{ticker}/analysis", name="/ticker/[ticker]/analysis")