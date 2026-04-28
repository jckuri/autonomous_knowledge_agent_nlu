import agentic.agents.agent_misc as agent_misc
import agentic.tools.tools as tools

from langchain_core.messages import HumanMessage, SystemMessage

from pydantic import BaseModel
from typing import Literal


class RouteOutput(BaseModel):
    # intent: Literal["knowledge", "reservation", "login"]
    intent: Literal["knowledge", "reserve"]


def route_node(state: agent_misc.AgentState):
    user_message = state["messages"][-1].content
    SYSTEM_MESSAGE = """You are a support assistant.
    
Determine the user's intent.

Valid intents:
- "knowledge": user is asking a question
- "reserve": user wants to book or reserve an experience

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
    if "stage" in state and state["stage"] == "reserve_experience": return "reserve_experience"
    return state["intent"]