# CS664 Term Project - Multi-Agent Routing System

A Flask app where an LLM (Gemini) splits a request into tasks and hands each one
to the right handler:

- weather and calendar: plain Python tools, no LLM
- food: an LLM agent that suggests a dish, using the weather if the user asked for it
- anything else: a normal chat reply

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
export GEMINI_API_KEY=your_key_here
```

Optional: `export HOME_CITY=Boston` sets the city used when a request doesn't
name one. Without it, the app guesses from your IP address, then falls back to
Bellevue.

## Run

```bash
python app.py
```

Open http://127.0.0.1:5001/ui/agent and try:

> Check the weather in Bellevue for tomorrow, recommend something to eat based
> on the weather, and add a dinner event to my calendar at 7 PM.

The left panel shows the answer. The right panel shows how the request was split
up and where each task went.

## Tests

```bash
pytest -v
pytest --cov=agents --cov=tools --cov=app --cov-report=term-missing
```

46 unit tests covering 98% of the code. The LLM and web requests are faked, so
no API key is needed. The uncovered lines create the real Gemini client and
start the server.

## Evaluation

```bash
python -m evaluations.run_evaluation
```

Runs the router against the real model, so it needs the API key. There are two
sets of prompts: 15 that check which actions the router picks and in what order,
and 9 that check that phrases like "this Friday at 3pm" become the right date and
time. Results are saved to `evaluations/results.json`.

The free Gemini tier allows 20 requests a day, fewer than one evaluation run
needs (24), so use a paid key.

## Project layout

```
app.py                 Flask routes
agents/
  orchestrator.py      splits a request into tasks and runs them
  food_agent.py        dish suggestions
  chat_agent.py        general chat, also the fallback
  llm.py               Gemini client and retries
tools/
  weather.py           weather and forecasts from Open-Meteo
  calendar_store.py    events in a local SQLite file
  location.py          default city
evaluations/           prompt sets and the evaluation script
tests/                 unit tests
templates/agent.html   the demo page
```

## Endpoints

| Route | Method | Purpose |
|---|---|---|
| `/ui/agent` | GET | demo page |
| `/api/smart_agent` | POST | main endpoint, body `{"prompt": "..."}` |
| `/chat` | POST | plain chat, body `{"prompt": "..."}` |
| `/calendar/events` | GET | saved calendar events |
| `/health` | GET | health check |
