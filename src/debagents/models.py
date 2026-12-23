from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq


load_dotenv()


gemini = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash-lite",
    timeout=60,
    max_retries=3
)


groq = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0.3,
    timeout=60,
    max_retries=3
)