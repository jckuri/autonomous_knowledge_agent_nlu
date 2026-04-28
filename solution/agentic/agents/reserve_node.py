import agentic.agents.agent_misc as agent_misc
import agentic.tools.tools as tools

from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from pydantic import BaseModel
#from typing import Literal
from pydantic import Field



# class AgentState(TypedDict, total=False):
#     messages: Annotated[List[BaseMessage], add_messages]
#     user: Dict
#     experiences: List[Dict]
#     selected_experience_id: str
#     selected_experience: Dict
#     last_error: str


class ExperienceSelection(BaseModel):
    experience_id: str = Field(description = "The exact experience_id selected from the available experiences.")



def experience_to_str(experience: dict, with_id: bool = False):
    s = ""
    if with_id: s += f"ID: {experience['experience_id']}, "
    s += f"Experience: {experience['title']}, Description: {experience['description']}, Location: {experience['location']}, When: {experience['when']}"
    return s


# class LoginOutput(BaseModel):
#     method: Literal["name", "email", "none"]
#     name: str
#     email: str


# def login_unsuccessful(error_message):
#     return {"intent": "login_completion", "last_error": error_message}


def show_experiences_node(state: agent_misc.AgentState):
    # user_message = state["messages"][-1].content
    experiences = tools.get_all_experiences(premium_allowed = True)
    experiences_str = "\n".join(f"{experience_to_str(experience)}\n" for experience in experiences)
    # for experience in experiences:
    #     experiences_str += f"{experience_to_str(experience)}\n"
    # return {"intent": "reserve_completion", "messages": [AIMessage(content = f"Which experience would you like to reserve:\n\n{experiences_str}")]}
    response = f"Which experience would you like to reserve?\n\n{experiences_str}"
    return {"stage": "reserve_experience", "messages": [AIMessage(content = response)]}


def reserve_experience_node(state: agent_misc.AgentState):
    user_message = state["messages"][-1].content
    experiences = tools.get_all_experiences(premium_allowed = True)
    experiences_str = "\n".join(f"{experience_to_str(experience, with_id = True)}" for experience in experiences)

    structured_llm = agent_misc.llm.with_structured_output(ExperienceSelection)

    selection = structured_llm.invoke([
        SystemMessage(content="""
You select exactly one experience from the provided list.

Rules:
- Select only one experience.
- The experience_id must be copied exactly from the list.
- Do not invent IDs.
"""),
        HumanMessage(content=f"""
USER REQUEST:
{user_message}

AVAILABLE EXPERIENCES:
{experiences_str}
""")
    ])
    experience = next(e for e in experiences if e["experience_id"] == selection.experience_id)
    response = f'You selected the experience: {experience["title"]}. ID: {selection.experience_id}'
    return {"stage": "", "messages": [AIMessage(content = response)]}


# def login_node(state: agent_misc.AgentState):
#     user_message = state["messages"][-1].content

#     SYSTEM_MESSAGE = """You are a support assistant.
    
# Determine the user's login method.

# Valid methods:
# - "name": user wants to login with its name
# - "email": user wants to login with its email
# - "none": user provides neither name nor email

# If unsure, answer "none".
# """
#     HUMAN_MESSAGE = f"""
# USER MESSAGE:
# {user_message}
# """
#     structured_llm = agent_misc.llm.with_structured_output(LoginOutput)
#     messages = [SystemMessage(content=SYSTEM_MESSAGE), HumanMessage(content=HUMAN_MESSAGE)]
#     response = structured_llm.invoke(messages)
#     method = response.method
#     if method == "none":
#         return login_unsuccessful("Login method not recognized. Please provide your name or email.")
#     else:
#         if method == "name":
#             user = tools.get_user_by_name(response.name)
#             if user is None: 
#                 return  login_unsuccessful("The name you provided doesn't exist in the database. Please provide your name or email.")
#         elif method == "email":
#             user = tools.get_user_by_email(response.email)
#             if user is None: 
#                 return  login_unsuccessful("The email you provided doesn't exist in the database. Please provide your name or email.")
#         else:
#             return  login_unsuccessful("Login method not recognized. Please provide your name or email.")
#         return {"intent": "login_completion", "user_id": user['user_id'], "last_error": ""}


# def login_completion_node(state: agent_misc.AgentState):
#     if state["last_error"] == "":
#         user_id = state["user_id"]
#         return {"messages": [AIMessage(content = f"Login successful. Welcome {user_id}.")]}
#     else:
#         return {"messages": [AIMessage(content = state["last_error"])]}
