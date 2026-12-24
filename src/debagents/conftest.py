import os

from dotenv import load_dotenv

# Deterministic tests do not submit provider requests, including on fresh installs.
load_dotenv()
os.environ.setdefault("GOOGLE_API_KEY", "test-placeholder")
os.environ.setdefault("GROQ_API_KEY", "test-placeholder")
os.environ.setdefault("TAVILY_API_KEY", "test-placeholder")
