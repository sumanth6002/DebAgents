
import json

from langchain.agents import create_agent
from langchain.agents.middleware import ToolCallLimitMiddleware
from langchain_core.messages import ToolMessage

from debagents.models import gemini
from debagents.tools import web_search
from debagents.prompts import RESEARCHER_PROMPT
from debagents.state import DebateState


researcher_agent = create_agent(
    model=gemini,
    tools=[web_search],
    system_prompt=RESEARCHER_PROMPT,
    middleware=[
        ToolCallLimitMiddleware(
            run_limit=3,
            exit_behavior="continue"
        )
    ]
)


def run_researcher(state: DebateState):
    """Gather external evidence for the debate."""

    response = researcher_agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": f"""
                    Debate topic: {state['topic']}
                    Context: {state['context']}

                    Investigate this topic using web search.
                    Gather balanced evidence for both sides.
                    Include actual source URLs in your summary.
                    """
                }
            ]
        },
        config={"recursion_limit": 15}
    )

    findings = response["messages"][-1].text

    sources = []
    seen_urls = set()

    for message in response["messages"]:

        if isinstance(message, ToolMessage):

            content = message.content

            if isinstance(content, str):
                try:
                    content = json.loads(content)
                except json.JSONDecodeError:
                    continue

            if isinstance(content, dict):

                for source in content.get("results", []):

                    url = source.get("url")

                    if url and url not in seen_urls:
                        sources.append(source)
                        seen_urls.add(url)

    return {
        "research_findings": findings,
        "research_sources": sources,
        "status": "in_progress"
    }
