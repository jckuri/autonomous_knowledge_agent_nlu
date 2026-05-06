import agentic.agents.agent_misc as agent_misc
import agentic.tools.tools as tools

from langchain_core.messages import HumanMessage, SystemMessage

from pydantic import BaseModel
from typing import Literal


class RouteOutput(BaseModel):
    intent: Literal["knowledge", "experience", "open_ticket"]


def route_node(state: agent_misc.AgentState):
    user = state["user"]
    if user["is_blocked"]: 
        response = f'The user "{user["full_name"]}" is blocked and cannot do anything. Contact the website admin in order to unblock you.'
        return {"intent": "end", "messages": [response]}
    user_message = state["messages"][-1].content
    SYSTEM_MESSAGE = """You are a support assistant.
    
Determine the user's intent.

Valid intents:
- "knowledge": user is asking a question
- "experience": user wants to book or reserve an experience
- "open_ticket": admin wants to resolve an open ticket

If unsure, answer "knowledge".
"""
    HUMAN_MESSAGE = f"""
USER MESSAGE:
{user_message}
"""
    structured_llm = agent_misc.llm.with_structured_output(RouteOutput)
    messages = [SystemMessage(content=SYSTEM_MESSAGE), HumanMessage(content=HUMAN_MESSAGE)]
    response = structured_llm.invoke(messages)
    return {"intent": response.intent}


def route_decision(state: agent_misc.AgentState):
    if "stage" in state and state["stage"] == "experience_reserve": return "experience_reserve"
    if "stage" in state and state["stage"] == "open_ticket_select": return "open_ticket_select"
    if "stage" in state and state["stage"] == "open_ticket_resolve": return "open_ticket_resolve"
    return state["intent"]
    