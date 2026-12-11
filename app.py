from flask import Flask, jsonify, request, render_template

from agents import orchestrator, chat_agent
from tools.calendar_store import list_events

app = Flask(__name__)


def read_request():
    """Return (body, prompt); prompt is "" unless the body is JSON with a string prompt."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        body = {}
    prompt = body.get("prompt")
    return body, prompt.strip() if isinstance(prompt, str) else ""


def bad_prompt():
    return jsonify({"error": "Send JSON with a non-empty 'prompt' string."}), 400


@app.route("/welcome")
def welcome():
    return "Hello from Yuqi's Flask App! (CS664 Multi-Agent Version)", 200


@app.route("/health")
def health_check():
    return jsonify({"status": "healthy", "checked_by": "Yuqi"}), 200


# --- Standalone chat endpoint ---

@app.route("/chat", methods=["POST"])
def chat():
    data, prompt = read_request()
    if not prompt:
        return bad_prompt()
    try:
        temperature = float(data.get("temperature", 0.4))
        max_tokens = int(data.get("max_output_tokens", 512))
    except (TypeError, ValueError):
        return jsonify({"error": "temperature and max_output_tokens must be numbers."}), 400
    try:
        return jsonify({"response": chat_agent.reply(prompt, temperature, max_tokens)}), 200
    except Exception as e:
        return jsonify({"error": f"Model unavailable: {e}"}), 503


# --- Multi-agent orchestration ---

@app.route("/ui/agent")
def agent_ui():
    return render_template("agent.html")


@app.route("/calendar/events")
def calendar_events():
    return jsonify(list_events()), 200


@app.route("/api/smart_agent", methods=["POST"])
def smart_agent_endpoint():
    _, user_input = read_request()
    if not user_input:
        return bad_prompt()

    tasks = orchestrator.route(user_input)
    if tasks is None:
        return jsonify({"error": "The router is unavailable right now. Please try again."}), 503

    # No task intent -> fall back to a general conversational reply.
    if not tasks:
        try:
            answer = chat_agent.reply(user_input)
        except Exception as e:
            return jsonify({"error": f"Model unavailable: {e}"}), 503
        return jsonify({
            "original_prompt": user_input,
            "parsed_intents": [],
            "execution_logs": ["[Orchestrator] No task intent -> General Chat Agent"],
            "final_response": ["[Chat Agent] " + answer],
        }), 200

    logs, results = orchestrator.execute(tasks)

    return jsonify({
        "original_prompt": user_input,
        "parsed_intents": tasks,
        "execution_logs": logs,
        "final_response": results,
    }), 200


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5001)
