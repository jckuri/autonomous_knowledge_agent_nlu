from typing_extensions import TypedDict
from typing import Annotated, List

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage

import agentic.agents.agent_misc as agent_misc
import agentic.agents.route_node as ro_node
import agentic.agents.knowledge_node as k_node
import agentic.agents.experience_node as e_node
import agentic.agents.open_ticket_node as ot_node


builder = StateGraph(agent_misc.AgentState)

builder.add_node("route", ro_node.route_node)
builder.add_node("knowledge_search", k_node.knowledge_search_node)
builder.add_node("experience_list", e_node.show_experiences_node)
builder.add_node("experience_reserve", e_node.reserve_experience_node)
builder.add_node("open_ticket_list", ot_node.show_open_tickets_node)
builder.add_node("open_ticket_select", ot_node.select_open_ticket_node)
builder.add_node("open_ticket_resolve", ot_node.resolve_open_ticket_node)

builder.add_edge(START, "route")
builder.add_conditional_edges(
    "route",
    ro_node.route_decision,
    {
        "knowledge": "knowledge_search",
        "experience": "experience_list", 
        "experience_reserve": "experience_reserve",
        "open_ticket": "open_ticket_list",
        "open_ticket_select": "open_ticket_select",
        "open_ticket_resolve": "open_ticket_resolve",
        "end": END
    },
)
builder.add_edge("knowledge_search", END)
builder.add_edge("experience_list", END)
builder.add_edge("experience_reserve", END)
builder.add_edge("open_ticket_list", END)
builder.add_edge("open_ticket_select", END)
builder.add_edge("open_ticket_resolve", END)

from langgraph.checkpoint.memory import InMemorySaver

checkpointer = InMemorySaver()
orchestrator = builder.compile(checkpointer = checkpointer)