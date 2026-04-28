#from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional
from sqlalchemy import create_engine

import utils
import uuid
from data.models import cultpass, udahub

BASE_DIR = Path(__file__).resolve().parents[2]
CORE_DB = BASE_DIR / "data" / "core" / "udahub.db"
EXTERNAL_DB = BASE_DIR / "data" / "external" / "cultpass.db"

core_db_engine = create_engine(f"sqlite:///{CORE_DB}", echo=False)
external_db_engine = create_engine(f"sqlite:///{EXTERNAL_DB}", echo=False)


def get_all_experiences(premium_allowed: bool):
    with utils.get_session(external_db_engine) as session:
        query = session.query(cultpass.Experience).filter(cultpass.Experience.slots_available > 0)
        if not premium_allowed:
            query = query.filter(cultpass.Experience.is_premium == False)
        experiences = query.order_by(cultpass.Experience.when.asc()).all()
        return [
            {
                "experience_id": exp.experience_id,
                "title": exp.title,
                "description": exp.description,
                "location": exp.location,
                "when": exp.when.strftime("%Y-%m-%d %H:%M"),
                "slots_available": exp.slots_available,
                "is_premium": bool(exp.is_premium),
            }
            for exp in experiences
        ]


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
    

# def get_user_by_email(email: str) -> Optional[Dict]:
#     with _connect(EXTERNAL_DB) as conn:
#         row = conn.execute(
#             """
#             SELECT u.user_id, u.full_name, u.email, u.is_blocked,
#                    s.status AS subscription_status, s.tier, s.monthly_quota
#             FROM users u
#             LEFT JOIN subscriptions s ON s.user_id = u.user_id
#             WHERE lower(u.email) = lower(?)
#             """,
#             (email.strip(),),
#         ).fetchone()
#     return dict(row) if row else None


# def get_user_by_name(name: str) -> Optional[Dict]:
#     with _connect(EXTERNAL_DB) as conn:
#         row = conn.execute(
#             """
#             SELECT u.user_id, u.full_name, u.email, u.is_blocked,
#                    s.status AS subscription_status, s.tier, s.monthly_quota
#             FROM users u
#             LEFT JOIN subscriptions s ON s.user_id = u.user_id
#             WHERE lower(u.full_name) = lower(?)
#             """,
#             (name.strip(),),
#         ).fetchone()
#     return dict(row) if row else None





# ticket_info = {
#     "status": "open",
#     "content": "I can't log in to my Cultpass account.",
#     "owner_id": cultpass_users[0]["id"],
#     "owner_name": cultpass_users[0]["name"],
#     "role": "user",
#     "channel": "chat",
#     "tags": "login, access",
# }

# with get_session(engine) as session:
#     user = session.query(udahub.User).filter_by(
#         account_id=account_id,
#         external_user_id=ticket_info["owner_id"],
#     ).first()
#     print(f"User: {user}")

#     if not user:
#         user = udahub.User(
#             user_id=str(uuid.uuid4()),
#             account_id=account_id,
#             external_user_id=ticket_info["owner_id"],
#             user_name=ticket_info["owner_name"],
#         )
#         print(f"User created: {user}")
    
#     ticket = udahub.Ticket(
#         ticket_id=str(uuid.uuid4()),
#         account_id=account_id,
#         user_id=user.user_id,
#         channel=ticket_info["channel"],
#     )
#     metadata = udahub.TicketMetadata(
#         ticket_id=ticket.ticket_id,
#         status=ticket_info["status"],
#         main_issue_type=None,
#         tags=ticket_info["tags"],
#     )

#     first_message = udahub.TicketMessage(
#         message_id=str(uuid.uuid4()),
#         ticket_id=ticket.ticket_id,
#         role=ticket_info["role"],
#         content=ticket_info["content"],
#     )

#     session.add_all([user, ticket, metadata, first_message])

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
    "role": "user",
    "channel": "chat"
}

def write_first_message_in_thread(external_user_id, message, tags) -> str:
    user = create_or_get_udahub_user(external_user_id)
    if user is None: 
        raise Exception(f"User ID {external_user_id} does not exist in the core database.")  
    with utils.get_session(core_db_engine) as session:
        ticket_id = str(uuid.uuid4())
        ticket = udahub.Ticket(
            ticket_id = ticket_id,
            account_id = ACCOUNT_ID,
            user_id = user["user_id"],
            channel = ticket_info["channel"]
        )
        metadata = udahub.TicketMetadata(
            ticket_id = ticket.ticket_id,
            status = ticket_info["status"],
            main_issue_type = None,
            tags = tags
        )
        message_id = str(uuid.uuid4())
        first_message = udahub.TicketMessage(
            message_id = message_id,
            ticket_id = ticket.ticket_id,
            role = ticket_info["role"],
            content = message
        )
        session.add_all([ticket, metadata, first_message])
        return ticket_id


def write_message_in_thread(ticket_id, message) -> str:
    with utils.get_session(core_db_engine) as session:
        message_id = str(uuid.uuid4())
        ticket_message = udahub.TicketMessage(
            message_id = message_id,
            ticket_id = ticket_id,
            role = ticket_info["role"],
            content = message
        )
        session.add_all([ticket_message])
        return message_id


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
        