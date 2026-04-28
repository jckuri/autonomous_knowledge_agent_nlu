import agentic.agents.agent_misc as agent_misc
import agentic.tools.tools as tools

from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from pydantic import BaseModel
from typing import Literal

class LoginOutput(BaseModel):
    method: Literal["name", "email", "none"]
    name: str
    email: str


def login_unsuccessful(error_message):
    return {"intent": "login_completion", "last_error": error_message}


def login_node(state: agent_misc.AgentState):
    user_message = state["messages"][-1].content

    SYSTEM_MESSAGE = """You are a support assistant.
    
Determine the user's login method.

Valid methods:
- "name": user wants to login with its name
- "email": user wants to login with its email
- "none": user provides neither name nor email

If unsure, answer "none".
"""
    HUMAN_MESSAGE = f"""
USER MESSAGE:
{user_message}
"""
    structured_llm = agent_misc.llm.with_structured_output(LoginOutput)
    messages = [SystemMessage(content=SYSTEM_MESSAGE), HumanMessage(content=HUMAN_MESSAGE)]
    response = structured_llm.invoke(messages)
    method = response.method
    if method == "none":
        return login_unsuccessful("Login method not recognized. Please provide your name or email.")
    else:
        if method == "name":
            user = tools.get_user_by_name(response.name)
            if user is None: 
                return  login_unsuccessful("The name you provided doesn't exist in the database. Please provide your name or email.")
        elif method == "email":
            user = tools.get_user_by_email(response.email)
            if user is None: 
                return  login_unsuccessful("The email you provided doesn't exist in the database. Please provide your name or email.")
        else:
            return  login_unsuccessful("Login method not recognized. Please provide your name or email.")
        return {"intent": "login_completion", "user_id": user['user_id'], "last_error": ""}


def login_completion_node(state: agent_misc.AgentState):
    if state["last_error"] == "":
        user_id = state["user_id"]
        return {"messages": [AIMessage(content = f"Login successful. Welcome {user_id}.")]}
    else:
        return {"messages": [AIMessage(content = state["last_error"])]}
