from langgraph.checkpoint.memory import InMemorySaver

from app.graph import build_graph

graph = build_graph(InMemorySaver())
config = {"configurable": {"thread_id": "smoke-1"}}

for text in ["Hi, my name is Asha.", "What is my name?"]:
    out = graph.invoke({"messages": [("user", text)]}, config)
    print(f"turn_count={out['turn_count']} | {out['messages'][-1].content}")