from agents.llm import generate


def reply(prompt, temperature=0.4, max_output_tokens=512):
    response = generate(prompt, {
        "system_instruction": "Answer in plain text, without markdown.",
        "temperature": float(temperature),
        "max_output_tokens": int(max_output_tokens),
    })
    return response.text or ""
