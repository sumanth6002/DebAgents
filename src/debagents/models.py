from dotenv import load_dotenv
from httpx import AsyncClient, AsyncHTTPTransport, BaseTransport, AsyncBaseTransport, HTTPTransport
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

load_dotenv()


class GoogleHttpTransport(BaseTransport, AsyncBaseTransport):
    """The adapter shares client_args between its sync and async HTTP clients."""

    def __init__(self):
        self.sync = HTTPTransport(retries=0)
        self.async_ = AsyncHTTPTransport(retries=0)

    def handle_request(self, request):
        return self.sync.handle_request(request)

    async def handle_async_request(self, request):
        return await self.async_.handle_async_request(request)

    def close(self):
        self.sync.close()

    async def aclose(self):
        await self.async_.aclose()


gemini = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash-lite",
    timeout=60,
    max_retries=0,
    max_tokens=4096,
    client_args={"transport": GoogleHttpTransport()},
)

groq_http = AsyncClient(timeout=60)
groq = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0.3,
    timeout=60,
    max_retries=0,
    max_tokens=2048,
    http_async_client=groq_http,
)


async def close_model_clients():
    try:
        await gemini.aclose()
    finally:
        await groq_http.aclose()
