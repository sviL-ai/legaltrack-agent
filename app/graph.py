from typing import Annotated, TypedDict

from langchain_core.messages import SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from app.config import settings

SYSTEM_PROMPT = (
    "You are a placeholder assistant for the LegalTrack agent service. "
    "Reply in one short sentence."
)


class State(TypedDict):
    messages: Annotated[list, add_messages]
    turn_count: int


def get_llm() -> ChatOpenAI:
    return ChatOpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        temperature=0,
        timeout=60,
        max_retries=2,
        max_tokens=200,
    )


def prepare(state: State) -> dict:
    # Pure-Python node: shows up as its own step in the trace and
    # proves state persists across calls on the same thread.
    return {"turn_count": state.get("turn_count", 0) + 1}


async def respond(state: State) -> dict:
    reply = await get_llm().ainvoke([SystemMessage(content=SYSTEM_PROMPT), *state["messages"]])
    return {"messages": [reply]}

def build_graph(checkpointer):
    builder = StateGraph(State)
    builder.add_node("prepare", prepare)
    builder.add_node("respond", respond)
    builder.add_edge(START, "prepare")
    builder.add_edge("prepare", "respond")
    builder.add_edge("respond", END)
    return builder.compile(checkpointer=checkpointer)