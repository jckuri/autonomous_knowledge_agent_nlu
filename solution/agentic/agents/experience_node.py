import agentic.agents.agent_misc as agent_misc
import agentic.tools.tools as tools

from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from pydantic import BaseModel
from pydantic import Field


class ExperienceSelection(BaseModel):
    experience_id: str = Field(description = "The exact experience_id selected from the available experiences. If there is no match, leave this field empty.")
    experience_title: str = Field(description = "The experience title.")
    experience_exists: bool = Field(description = "Does the experience the user wants exists in the list of available experiences? Yes or no?")


class ValidExperience(BaseModel):
    valid_experience: bool = Field(description = "Is the experience selected by the user a valid travel experience? Yes or no?")


def experience_to_str(experience: dict, with_id: bool):
    s = ""
    if with_id: s += f"ID: {experience['experience_id']}, "
    s += f"Experience: {experience['title']}, Description: {experience['description']}, Location: {experience['location']}, When: {experience['when']}"
    return s


def valid_experience(experience, user_reservations):
    experience_reservations = tools.get_reservations_of_experience(experience["experience_id"])
    experience_slots_available = experience["slots_available"]
    if len(experience_reservations) >= experience_slots_available: return False
    for user_reservation in user_reservations:
        if user_reservation["experience_id"] == experience["experience_id"]:
            return False
    return True


def get_user_subscription_and_reservations(user_id):
    subscription = tools.get_subscription(user_id)
    user_reservations = tools.get_reservations_of_user(user_id)
    return subscription, user_reservations


def get_available_experiences(state: agent_misc.AgentState):
    user = state["user"]
    subscription, user_reservations = get_user_subscription_and_reservations(user["user_id"])
    user_premium = subscription["tier"] == "premium"
    user_monthly_quota = subscription["monthly_quota"]
    if len(user_reservations) >= user_monthly_quota: return []
    experiences = tools.get_all_experiences(premium_allowed = True)
    available_experiences = [experience for experience in experiences if valid_experience(experience, user_reservations)]
    return available_experiences


def user_reservations_to_string(user_id):
    user = tools.get_user(user_id)
    subscription = tools.get_subscription(user_id)
    s = ''
    s += f'User: {user["full_name"]}\n'
    s += f'Subscription: {subscription["tier"]}\n'
    s += f'Quota: {subscription["monthly_quota"]}\n'
    s += '\nReservations:\n'
    user_reservations = tools.get_reservations_of_user(user_id)
    for reservation in user_reservations:
        experience = tools.get_experience(reservation['experience_id'])
        s += f'  {experience["title"]}\n'
    return s


def get_experiences_string(experiences, with_id: bool):
    return "\n".join(f"{experience_to_str(experience, with_id)}" for experience in experiences)


def show_experiences_node(state: agent_misc.AgentState):
    user_query = state["messages"][-1].content
    user = state["user"]
    ticket_id = tools.write_first_message_in_thread(external_user_id = user['user_id'], message = user_query, message_role = "user")
    subscription, user_reservations = get_user_subscription_and_reservations(user["user_id"])
    user_monthly_quota = subscription["monthly_quota"]
    n_reservations = len(user_reservations)
    if n_reservations >= user_monthly_quota: 
        response = f"You cannot reserve more experiences. Because you already reserved {n_reservations} travel experiences and your quota is {user_monthly_quota}."
        message_id = tools.write_message_in_thread(ticket_id, message = response, message_role = "ai")
        tools.update_summary_and_tags_of_ticket(ticket_id, status = "closed")
        return {"stage": "", "ticket_id": "", "messages": [AIMessage(content = response)]}        
    experiences = get_available_experiences(state)
    experiences_str = get_experiences_string(experiences, with_id = False)
    response = f"Which experience would you like to reserve?\n\n{experiences_str}"
    message_id = tools.write_message_in_thread(ticket_id, message = response, message_role = "ai")
    return {"stage": "experience_reserve", "ticket_id": ticket_id, "messages": [AIMessage(content = response)]}


def is_valid_experience(user_message):
    HUMAN_MESSAGE = f"""
TRAVEL EXPERIENCE:
{user_message}
"""
    structured_llm = agent_misc.llm.with_structured_output(ValidExperience)
    messages = [HumanMessage(content = HUMAN_MESSAGE)]
    response = structured_llm.invoke(messages)
    return response.valid_experience


def get_experience(experiences, experience_id):
    return next((e for e in experiences if e["experience_id"] == experience_id), None)
    

def reserve_experience_node(state: agent_misc.AgentState):
    user_message = state["messages"][-1].content
    user = state["user"]
    experiences = get_available_experiences(state)
    experiences_str = get_experiences_string(experiences, with_id = True)
    SYSTEM_MESSAGE = """
You select exactly one experience from the provided list.

Rules:
- Select only one experience.
- The experience_id must be copied exactly from the list.
- Do not invent IDs.
- If there is no match, don't select an experience ID.
"""
    HUMAN_MESSAGE = f"""
USER REQUEST:
{user_message}

AVAILABLE EXPERIENCES:
{experiences_str}
"""
    structured_llm = agent_misc.llm.with_structured_output(ExperienceSelection)
    messages = [SystemMessage(content = SYSTEM_MESSAGE), HumanMessage(content = HUMAN_MESSAGE)]
    selection = structured_llm.invoke(messages)
    if selection.experience_exists:
        experience = get_experience(experiences, selection.experience_id)
        user_id = user["user_id"]
        tools.reserve_experience(user_id, selection.experience_id)
        response = f'User \"{user["full_name"]}\" reserved experience \"{experience["title"]}\"'
        ticket_id = state["ticket_id"]
        message_id = tools.write_message_in_thread(ticket_id, message = response, message_role = "ai")
        tools.update_summary_and_tags_of_ticket(ticket_id, status = "closed")
        return {"stage": "", "ticket_id": "", "messages": [AIMessage(content = response)]}
    else:
        experience = None
        valid_experience = is_valid_experience(user_message)
        response = f'Experience ID: None\nExperience: {user_message}\nExists? {selection.experience_exists}\nValid travel experience? {valid_experience}'
        ticket_id = state["ticket_id"]
        message_id = tools.write_message_in_thread(ticket_id, message = response, message_role = "ai")
        status = "open" if valid_experience else "closed"
        tools.update_summary_and_tags_of_ticket(ticket_id, status)
        return {"stage": "", "ticket_id": "", "messages": [AIMessage(content = response)]}
