from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from pydantic import BaseModel
from pydantic import Field

import agentic.agents.agent_misc as agent_misc
import agentic.tools.tools as tools


# Table: ticket_messages
#   message_id (VARCHAR)
#   ticket_id (VARCHAR)
#   role (VARCHAR(6))
#   content (TEXT)
#   created_at (DATETIME)

# Table: ticket_metadata
#   ticket_id (VARCHAR)
#   status (VARCHAR)
#   main_issue_type (VARCHAR)
#   tags (TEXT)
#   created_at (DATETIME)
#   updated_at (DATETIME)

# Table: tickets
#   ticket_id (VARCHAR)
#   account_id (VARCHAR)
#   user_id (VARCHAR)
#   channel (VARCHAR)
#   created_at (DATETIME)


class TicketSelection(BaseModel):
    ticket_id: str = Field(description = "The exact ticket_id selected from the available tickets. If there is no match, leave this field empty.")
    ticket_exists: bool = Field(description = "Does the ticket the user wants exists in the list of open tickets? Yes or no?")


def ticket_to_str(ticket: dict, with_id: bool = True):
    s = ""
    if with_id: 
        s += f"ID: {ticket['ticket_id']}, "
    user = tools.get_udahub_user(ticket['user_id'])
    s += f"User: \"{user['user_name']}\", "
    s += f"Summary: \"{ticket['main_issue_type']}\", "
    s += f"Tags: \"{ticket['tags']}\", "
    s += f"Status: \"{ticket['status']}\""
    return s


def get_user_tickets_string(user_id):
    tickets = tools.get_tickets_of_user(user_id)
    return "\n\n".join(ticket_to_str(ticket, with_id = False) for ticket in tickets)


def get_tickets_string(tickets, with_id: bool):    
    return "\n".join(f"{i}. {ticket_to_str(ticket, with_id)}" for i, ticket in enumerate(tickets, 1))


def show_open_tickets_node(state: agent_misc.AgentState):
    user = state["user"]
    if not user["is_admin"]:
        response = f'The user "{user["full_name"]}" is not an admin and cannot resolve open tickets.'
        return {"stage": "", "messages": [AIMessage(content = response)]}    
    tickets = tools.get_tickets(status = "open")
    tickets_str = get_tickets_string(tickets, with_id = False)
    response = f"Which ticket would you like to resolve?\n\n{tickets_str}"
    return {"stage": "open_ticket_select", "messages": [AIMessage(content = response)]}


def select_open_ticket_node(state: agent_misc.AgentState):
    user_message = state["messages"][-1].content
    tickets = tools.get_tickets(status = "open")
    tickets_str = get_tickets_string(tickets, with_id = True)
    SYSTEM_MESSAGE = """
You select exactly one ticket from the provided list.

Rules:
- Select only one ticket.
- The ticket_id must be copied exactly from the list.
- Do not invent IDs.
- If there is no match, don't select a ticket ID.
"""
    HUMAN_MESSAGE = f"""
USER REQUEST:
{user_message}

AVAILABLE TICKETS:
{tickets_str}
"""
    structured_llm = agent_misc.llm.with_structured_output(TicketSelection)
    messages = [SystemMessage(content = SYSTEM_MESSAGE), HumanMessage(content = HUMAN_MESSAGE)]
    selection = structured_llm.invoke(messages)
    if selection.ticket_exists:
        #tools.update_summary_and_tags_of_ticket(selection.ticket_id, status = "open")
        response = f'You selected the following thread:\n'
        response += tools.compute_thread(selection.ticket_id)
        response += f'\nWrite your resolution for this ticket. Your message will be added to the thread and the user will be notified via email.\n'
        response += f'Leave your response empty if you can to cancel this process.'
        return {"stage": "open_ticket_resolve", "ticket_id": selection.ticket_id, "messages": [AIMessage(content = response)]}
    else:
        response = "The ticket you want does not exist. Select an existent ticket next time."
        return {"stage": "", "ticket_id": "", "messages": [AIMessage(content = response)]}


def send_email(user, resolution):
    print(f'The resolution was sent to {user["email"]}.')


def resolve_open_ticket_node(state: agent_misc.AgentState):
    user_message = state["messages"][-1].content.strip()
    user = state["user"]
    if user_message == "":
        response = "Since you leave your response empty, this process has been cancelled."
        return {"stage": "", "ticket_id": "", "messages": [AIMessage(content = response)]}
    ticket_id = state["ticket_id"]
    response = f'Your resolution was added to the thread \"{ticket_id}\" and the user \"{user["full_name"]}\" will be notified to the email \"{user["email"]}\".'
    response += f'\n\nRESOLUTION:\n{user_message}'
    resolution = f'Hello {user["full_name"]}.\n\n{user_message}'
    send_email(user, resolution)
    message_id = tools.write_message_in_thread(ticket_id, message = resolution, message_role = "system")
    tools.update_summary_and_tags_of_ticket(ticket_id, status = "closed")
    return {"stage": "", "ticket_id": "", "messages": [AIMessage(content = response)]}