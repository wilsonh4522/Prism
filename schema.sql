CREATE TABLE if NOT EXISTS analyses (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now(),
    price NUMERIC,
    spy_price NUMERIC,
    summary TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    analysis_id INTEGER NOT NULL REFERENCES analyses(id),
    model TEXT NOT NULL,
    rating TEXT,
    score INTEGER,
    confidence TEXT,
    report TEXT NOT NULL
);