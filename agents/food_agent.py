from agents.llm import generate


def build_prompt(location, weather=None):
    if weather:
        ask = (f"The weather there is {weather}. Recommend one specific type of "
               "dish or cuisine that suits this weather")
    else:
        ask = "Recommend one specific type of dish or cuisine worth trying there"
    return (f"You are a local food expert in {location}. {ask}, and give a "
            "one-sentence rationale. Answer in plain text, without markdown.")


def recommend(location, weather=None):
    response = generate(build_prompt(location, weather), {"temperature": 0.7})
    text = (response.text or "No recommendation available.").strip()
    return f"[Food Agent] {text}"
