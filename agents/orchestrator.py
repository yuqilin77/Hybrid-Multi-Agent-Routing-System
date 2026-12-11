import json
from datetime import date, timedelta

from agents import food_agent
from agents.llm import generate
from tools.calendar_store import calendar_tool
from tools.location import home_city
from tools.weather import get_weather

SUPPORTED_ACTIONS = {"weather", "food", "calendar"}
LABELS = {"weather": "Weather Tool", "food": "Food Agent", "calendar": "Calendar Tool"}


def build_prompt(user_input, today):
    tomorrow = (today + timedelta(days=1)).isoformat()
    return (
        "You are a strict task orchestrator. Parse the user's natural language "
        "input into a JSON array of tasks.\n"
        "Each task MUST contain an 'action' field. Supported actions: "
        "'weather', 'food', 'calendar'.\n"
        "Extract relevant parameters like 'location', 'date', 'time', or 'event' "
        "if present.\n"
        f"Today is {today.isoformat()} ({today:%A}). For a weather task, give "
        "'date' as YYYY-MM-DD, working out words like 'tomorrow' or 'Friday' "
        "from today's date. Leave 'date' out if the user gives none.\n"
        "For a calendar task, give 'time' as YYYY-MM-DD HH:MM in 24-hour time, "
        "worked out the same way; if the user names a day but no time of day, "
        "give just YYYY-MM-DD.\n"
        "When a request needs both weather and food, put 'weather' before 'food' "
        "so the food recommendation can use the weather as context.\n"
        "If the user asks for food and describes the weather (for example cold, "
        "rainy or hot), also add a weather task for that place before the food task.\n"
        "If no supported intents are found, return an empty array [].\n\n"
        "Example output:\n"
        f'[{{"action": "weather", "location": "Bellevue", "date": "{tomorrow}"}}, '
        '{"action": "food", "location": "Bellevue"}, '
        f'{{"action": "calendar", "event": "Dinner", "time": "{tomorrow} 19:00"}}]\n\n'
        f"User Input: {user_input}"
    )


def route(user_input, today=None):
    """Split the request into tasks: [] means no task, None means the router failed."""
    prompt = build_prompt(user_input, today or date.today())
    try:
        response = generate(prompt, {"temperature": 0.0,
                                     "response_mime_type": "application/json"})
        tasks = json.loads(response.text or "[]")
    except Exception as e:
        print(f"[Router] failed: {e}")
        return None

    if not isinstance(tasks, list):
        print(f"[Router] expected a JSON array, got: {tasks!r}")
        return None
    return [t for t in tasks
            if isinstance(t, dict) and t.get("action") in SUPPORTED_ACTIONS]


def param(task, key, default):
    """Read a task parameter, falling back when the model left it null or blank."""
    return str(task.get(key) or "").strip() or default


def execute(tasks):
    """Run the tasks and return (logs, results)."""
    logs, results = [], []

    # Weather must run before food so food can use it, whatever order the router gave.
    ordered = sorted(tasks, key=lambda t: t["action"] != "weather")
    if ordered != tasks:
        logs.append("[Orchestrator] Reordered tasks so weather runs first")

    weather_by_city = {}  # only weather the user asked for; food uses it for the same city
    last_city = None

    for task in ordered:
        action = task["action"]
        try:
            if action == "weather":
                loc = param(task, "location", "")
                if not loc:
                    loc = home_city()
                    logs.append(f"[Orchestrator] No city given, using {loc}")
                day = param(task, "date", "today")
                logs.append(f"[Orchestrator] Dispatch -> Weather Tool (loc={loc}, date={day})")
                w = get_weather(loc, day)
                if w["ok"]:
                    weather_by_city[loc.strip().lower()] = w["condition"]
                last_city = loc
                results.append("[Weather Tool] " + w["summary"])

            elif action == "food":
                loc = param(task, "location", last_city or "")
                if not loc:
                    loc = home_city()
                    logs.append(f"[Orchestrator] No city given, using {loc}")
                condition = weather_by_city.get(loc.strip().lower())
                logs.append(f"[Orchestrator] Dispatch -> Food Agent "
                            f"(loc={loc}, weather={condition or 'none'})")
                results.append(food_agent.recommend(loc, condition))

            elif action == "calendar":
                event = param(task, "event", "Event")
                time = param(task, "time", "TBD")
                logs.append(f"[Orchestrator] Dispatch -> Calendar Tool (event={event}, time={time})")
                results.append(calendar_tool(event, time))

        except Exception as e:
            # One failed task shouldn't lose the others' results.
            logs.append(f"[Orchestrator] {LABELS[action]} failed: {e}")
            results.append(f"[{LABELS[action]}] Could not complete this task right now.")

    return logs, results
