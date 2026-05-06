#from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional
from sqlalchemy import create_engine
import uuid
from datetime import datetime
from langchain_core.messages import HumanMessage, SystemMessage

import utils
from data.models import cultpass, udahub
import agentic.agents.agent_misc as agent_misc


BASE_DIR = Path(__file__).resolve().parents[2]
CORE_DB = BASE_DIR / "data" / "core" / "udahub.db"
EXTERNAL_DB = BASE_DIR / "data" / "external" / "cultpass.db"

core_db_engine = create_engine(f"sqlite:///{CORE_DB}", echo=False)
external_db_engine = create_engine(f"sqlite:///{EXTERNAL_DB}", echo=False)


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def search_knowledge(query: str, limit: int = 5) -> List[Dict]:
    """Simple keyword-overlap search over the knowledge base."""
    keywords = [kw.lower() for kw in re.findall(r"[a-zA-Z']+", query) if len(kw) > 2]
    if not keywords:
        keywords = [query.lower().strip()]

    with _connect(CORE_DB) as conn:
        rows = conn.execute(
            "SELECT article_id, title, content, tags FROM knowledge"
        ).fetchall()

    scored = []
    for row in rows:
        haystack = " ".join([
            row["title"] or "",
            row["content"] or "",
            row["tags"] or "",
        ]).lower()
        score = sum(1 for kw in keywords if kw in haystack)
        if score:
            scored.append({
                "score": score,
                "article_id": row["article_id"],
                "title": row["title"],
                "content": row["content"],
                "tags": row["tags"],
            })

    scored.sort(key=lambda x: (-x["score"], x["title"]))
    return scored[:limit]


def get_user(user_id: str) -> dict:
    with _connect(EXTERNAL_DB) as conn:
        row = conn.execute("SELECT * FROM users WHERE user_id == ?", (user_id, )).fetchone()
    return dict(row) if row else None
    

def get_udahub_user(user_id):
    with utils.get_session(core_db_engine) as session:
        user = session.query(udahub.User).filter_by(user_id = user_id).first()
        if user is None: 
            raise Exception(f'User with ID "{user_id}" was not found.')
        return user_to_dict(user)


ACCOUNT_ID = "cultpass"


def user_to_dict(user: udahub.User):
    return {
        'user_id': user.user_id, 
        'account_id': user.account_id, 
        'external_user_id': user.external_user_id, 
        'user_name': user.user_name, 
        'created_at': user.created_at,
        'updated_at': user.updated_at
    }


def create_or_get_udahub_user(external_user_id) -> dict:
    e_user = get_user(external_user_id)
    if e_user is None:
        raise Exception(f"User ID {external_user_id} does not exist in the external database.")    
    with utils.get_session(core_db_engine) as session:
        user = session.query(udahub.User).filter_by(
            account_id = ACCOUNT_ID,
            external_user_id = external_user_id,
        ).first()
        if user is None:
            user = udahub.User(
                user_id = external_user_id,
                account_id = ACCOUNT_ID,
                external_user_id = external_user_id,
                user_name = e_user["full_name"],
            )
            session.add_all([user])
        return user_to_dict(user)
    return None

def get_all_udahub_users():
    with utils.get_session(core_db_engine) as session:
        query = session.query(udahub.User)
        users = [user_to_dict(u) for u in query]
        return users
    return None


ticket_info = {
    "status": "open",
    "channel": "chat"
}

def write_first_message_in_thread(external_user_id, message, message_role) -> str:
    user = create_or_get_udahub_user(external_user_id)
    if user is None: 
        raise Exception(f"User ID {external_user_id} does not exist in the core database.")  
    with utils.get_session(core_db_engine) as session:
        now = datetime.utcnow()
        ticket_id = str(uuid.uuid4())
        ticket = udahub.Ticket(
            ticket_id = ticket_id,
            account_id = ACCOUNT_ID,
            user_id = user["user_id"],
            channel = ticket_info["channel"],
            created_at = now
        )
        metadata = udahub.TicketMetadata(
            ticket_id = ticket.ticket_id,
            status = ticket_info["status"],
            main_issue_type = "",
            tags = "",
            created_at = now
        )
        message_id = str(uuid.uuid4())
        first_message = udahub.TicketMessage(
            message_id = message_id,
            ticket_id = ticket.ticket_id,
            role = message_role,
            content = message,
            created_at = now
        )
        session.add_all([ticket, metadata, first_message])
        return ticket_id


def write_message_in_thread(ticket_id, message, message_role) -> str:
    with utils.get_session(core_db_engine) as session:
        message_id = str(uuid.uuid4())
        ticket_message = udahub.TicketMessage(
            message_id = message_id,
            ticket_id = ticket_id,
            role = message_role,
            content = message
        )
        session.add_all([ticket_message])
        return message_id


def update_ticket_metadata(ticket_id, status, summary, tags):
    with utils.get_session(core_db_engine) as session:
        metadata = (
            session.query(udahub.TicketMetadata)
            .filter_by(ticket_id=ticket_id)
            .first()
        )
        if metadata is None:
            raise Exception(f"Ticket metadata for ticket_id {ticket_id} does not exist.")
        metadata.status = status
        metadata.main_issue_type = summary
        metadata.tags = tags
        metadata.updated_at = datetime.utcnow()


def get_ticket(ticket_id):
    with utils.get_session(core_db_engine) as session:
        query = (
            session.query(udahub.Ticket, udahub.TicketMetadata)
            .join(udahub.TicketMetadata, udahub.Ticket.ticket_id == udahub.TicketMetadata.ticket_id)
            .filter(udahub.Ticket.ticket_id == ticket_id)
        )
        ticket = next(ticket_and_metadata_to_dict(ticket, metadata) for ticket, metadata in query)
        return ticket        


def messages_in_thread_to_string(ticket_id):
    messages = get_all_messages_in_thread(ticket_id)
    s = ""
    for message in messages:
        role = get_role(message['role']).upper()
        s += f"    {role}: {message['content']}\n"
    return s
    

def compute_thread(ticket_id):
    ticket = get_ticket(ticket_id)
    # print(f'ticket={ticket}')
    thread = f'Ticket ID: {ticket_id}.\n'
    user = get_udahub_user(ticket['user_id'])
    thread += f"User: {user['user_name']}\n"
    thread += f'Summary: \"{ticket["main_issue_type"]}\"\n'
    thread += f'Tags: \"{ticket["tags"]}\"\n'
    thread += messages_in_thread_to_string(ticket_id)
    return thread


from pydantic import BaseModel
from pydantic import Field


class SummaryAndTags(BaseModel):
    summary: str = Field(description = "A brief summary of all the thread. Emphasize what the user wants.")
    tags: str = Field(description = "The tags are the most important concepts that represent all the thread. Separate them by commas.")


def compute_summary_and_tags_of_thread(thread: str):
    HUMAN_MESSAGE = f"""
THREAD:
{thread}

Provide a clear, concise answer:
"""
    structured_llm = agent_misc.llm.with_structured_output(SummaryAndTags)
    messages = [HumanMessage(content=HUMAN_MESSAGE)]
    answer = structured_llm.invoke(messages)
    return answer.summary, answer.tags


def update_summary_and_tags_of_ticket(ticket_id, status):
    thread = messages_in_thread_to_string(ticket_id)
    summary, tags = compute_summary_and_tags_of_thread(thread)
    update_ticket_metadata(ticket_id, status, summary, tags)


def get_role(role):
    if role == udahub.RoleEnum.user: return "user"
    if role == udahub.RoleEnum.ai: return "ai"
    if role == udahub.RoleEnum.agent: return "agent"
    if role == udahub.RoleEnum.system: return "system"
    return ""


def ticket_message_to_dict(ticket_message):
    if ticket_message is None:
        return None
    return {
        'message_id': ticket_message.message_id,
        'ticket_id': ticket_message.ticket_id,
        'role': ticket_message.role,
        'content': ticket_message.content
    }
    

def get_all_messages_in_thread(ticket_id):
    with utils.get_session(core_db_engine) as session:
        query = session.query(udahub.TicketMessage).filter_by(ticket_id = ticket_id)
        messages = [ticket_message_to_dict(message) for message in query]
        return messages
    raise Exception("Ticket messages could not be extracted from the core database.")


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


def ticket_and_metadata_to_dict(ticket, metadata):
    d = {}
    d["ticket_id"] = ticket.ticket_id
    d["user_id"] = ticket.user_id
    d["status"] = metadata.status
    d["main_issue_type"] = metadata.main_issue_type
    d["tags"] = metadata.tags
    return d

def get_tickets(status):
    with utils.get_session(core_db_engine) as session:
        query = (
            session.query(udahub.Ticket, udahub.TicketMetadata)
            .join(udahub.TicketMetadata, udahub.Ticket.ticket_id == udahub.TicketMetadata.ticket_id)
            .filter(udahub.TicketMetadata.status == status)
        )
        open_tickets = []
        for ticket, metadata in query.all():
            d = ticket_and_metadata_to_dict(ticket, metadata)
            open_tickets.append(d)
        return open_tickets
    raise Exception("Open tickets could not be extracted from the core database.")


def get_tickets_of_user(user_id):
    with utils.get_session(core_db_engine) as session:
        query = (
            session.query(udahub.Ticket, udahub.TicketMetadata)
            .join(udahub.TicketMetadata, udahub.Ticket.ticket_id == udahub.TicketMetadata.ticket_id)
            .filter(udahub.Ticket.user_id == user_id)
        )
        open_tickets = []
        for ticket, metadata in query.all():
            d = ticket_and_metadata_to_dict(ticket, metadata)
            open_tickets.append(d)
        return open_tickets
    raise Exception("Open tickets could not be extracted from the core database.")


def reserve_experience(user_id, experience_id):
    with utils.get_session(external_db_engine) as session:
        reservation_id = str(uuid.uuid4())[:6]
        reservation = cultpass.Reservation(
            reservation_id = reservation_id,
            user_id = user_id,
            experience_id = experience_id,
            status = "reserved"
        )    
        session.add_all([reservation])


def subscription_to_dict(s):
    d = {}
    d["subscription_id"] = s.subscription_id
    d["user_id"] = s.user_id
    d["status"] = s.status
    d["tier"] = s.tier
    d["monthly_quota"] = s.monthly_quota
    d["started_at"] = s.started_at
    d["ended_at"] = s.ended_at
    d["created_at"] = s.created_at      
    d["updated_at"] = s.updated_at    
    return d


def get_subscription(user_id):
    with utils.get_session(external_db_engine) as session:
        query = (
            session.query(cultpass.User, cultpass.Subscription)
            .join(cultpass.Subscription, cultpass.Subscription.user_id == cultpass.User.user_id)
            .filter(cultpass.User.user_id == user_id)
        )
        subscription1 = next((subscription_to_dict(subscription) for user, subscription in query), None)
        return subscription1


def experience_to_dict(exp):
    d = {}
    d["experience_id"] = exp.experience_id
    d["title"] = exp.title
    d["description"] = exp.description
    d["location"] = exp.location
    d["when"] = exp.when.strftime("%Y-%m-%d %H:%M")
    d["slots_available"] = exp.slots_available
    d["is_premium"] = bool(exp.is_premium)
    return d
    

def get_all_experiences(premium_allowed: bool):
    with utils.get_session(external_db_engine) as session:        
        query = session.query(cultpass.Experience)
        if not premium_allowed:
            query = query.filter(cultpass.Experience.is_premium == False)            
        experiences = query.order_by(cultpass.Experience.when.asc()).all()
        return [experience_to_dict(exp) for exp in experiences]


def get_experience(experience_id):
    with utils.get_session(external_db_engine) as session:        
        query = session.query(cultpass.Experience).filter(cultpass.Experience.experience_id == experience_id)
        experience = next((experience_to_dict(e) for e in query), None)
        return experience


def reservation_to_dict(r):
    d = {}
    d["reservation_id"] = r.reservation_id
    d["user_id"] = r.user_id
    d["experience_id"] = r.experience_id
    d["status"] = r.status
    d["created_at"] = r.created_at
    d["updated_at"] = r.updated_at
    return d


def get_reservations_of_experience(experience_id):
    with utils.get_session(external_db_engine) as session:
        query = session.query(cultpass.Reservation).filter(cultpass.Reservation.experience_id == experience_id)
        return [reservation_to_dict(r) for r in query]


def get_reservations_of_user(user_id):
    with utils.get_session(external_db_engine) as session:
        query = session.query(cultpass.Reservation).filter(cultpass.Reservation.user_id == user_id)
        return [reservation_to_dict(r) for r in query]