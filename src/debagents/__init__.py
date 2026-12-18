from debagents.models import gemini, groq


def main():
    prompt = "Explain Agentic AI in one sentence."

    gemini_response = gemini.invoke(prompt)
    print("Gemini:", gemini_response.text)

    groq_response = groq.invoke(prompt)
    print("Groq:", groq_response.text)