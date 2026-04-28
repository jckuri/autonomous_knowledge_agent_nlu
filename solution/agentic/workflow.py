from typing_extensions import TypedDict
from typing import Annotated, List

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage

import agentic.agents.agent_misc as agent_misc
import agentic.agents.system_message_node as sm_node
import agentic.agents.route_node as ro_node
import agentic.agents.knowledge_node as k_node
#import agentic.agents.login_node as l_node
import agentic.agents.reserve_node as re_node


builder = StateGraph(agent_misc.AgentState)

builder.add_node("system_message", sm_node.system_message_node)
builder.add_node("route", ro_node.route_node)
builder.add_node("knowledge", k_node.knowledge_node)
# builder.add_node("login", l_node.login_node)
# builder.add_node("login_completion", l_node.login_completion_node)
builder.add_node("show_experiences", re_node.show_experiences_node)
builder.add_node("reserve_experience", re_node.reserve_experience_node)

builder.add_edge(START, "system_message")
builder.add_edge("system_message", "route")
builder.add_conditional_edges(
    "route",
    ro_node.route_decision,
    {
        "knowledge": "knowledge",
        # "login": "login"
        "reserve": "show_experiences", 
        "reserve_experience": "reserve_experience"
    },
)
builder.add_edge("knowledge", END)
# builder.add_edge("login", "login_completion")
# builder.add_edge("login_completion", END)
builder.add_edge("show_experiences", END)
builder.add_edge("reserve_experience", END)

from langgraph.checkpoint.memory import InMemorySaver

checkpointer = InMemorySaver()
orchestrator = builder.compile(checkpointer = checkpointer)