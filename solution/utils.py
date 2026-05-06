import os
from sqlalchemy import create_engine, Engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base
from contextlib import contextmanager
from langchain_core.messages import (
    SystemMessage,
    HumanMessage, 
)
from langgraph.graph.state import CompiledStateGraph

import agentic.tools.tools as tools
from agentic.workflow import orchestrator


Base = declarative_base()


def reset_db(db_path: str, echo: bool = True):
    """Drops the existing udahub.db file and recreates all tables."""

    # Remove the file if it exists
    if os.path.exists(db_path):
        os.remove(db_path)
        print(f"✅ Removed existing {db_path}")

    # Create a new engine and recreate tables
    engine = create_engine(f"sqlite:///{db_path}", echo=echo)
    Base.metadata.create_all(engine)
    print(f"✅ Recreated {db_path} with fresh schema")


@contextmanager
def get_session(engine: Engine):
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        yield session
        session.commit()
    except:
        session.rollback()
        raise
    finally:
        session.close()


def model_to_dict(instance):
    """Convert a SQLAlchemy model instance to a dictionary."""
    return {
        column.name: getattr(instance, column.name)
        for column in instance.__table__.columns
    }


def get_config(thread_id: str):
    return {"configurable": {"thread_id": thread_id}}


INITIAL_MESSAGE_FOR_USER = \
"""I am a specialized support assistant. My main functions are:
- to answer your questions about login issues, subscription management, event reservations, and your CultPass subscription;
- and to reserve travel experiences for you.

What can I do for you?
"""

INITIAL_MESSAGE_FOR_ADMIN = \
"""I am a specialized support assistant. My main functions are:
- to answer your questions about login issues, subscription management, event reservations, and your CultPass subscription;
- to reserve travel experiences for you.
- and to resolve open tickets of users.

What can I do for you?
"""

def get_initial_message(user_name, is_admin):
    initial_message = INITIAL_MESSAGE_FOR_ADMIN if is_admin else INITIAL_MESSAGE_FOR_USER
    role = "admin " if is_admin else ""
    return f'Welcome {role}{user_name}.\n\n{initial_message}'


def chat_interface(agent:CompiledStateGraph, user_id:str, thread_id:str):
    user = tools.get_user(user_id)
    if user is None:
        print(f'ERROR: User ID not found: {user_id}')
        return
    print(get_initial_message(user["full_name"], user["is_admin"]))
    messages = [SystemMessage(content = f"thread_id: {thread_id}")]
    while True:
        user_input = input("USER: ")
        if user_input.lower() in ["quit", "exit", "q"]:
            print("Assistant: Goodbye!")
            break
        messages = [HumanMessage(content=user_input)]
        trigger = {"messages": messages, "user": user}
        config = get_config(thread_id)        
        result = agent.invoke(input=trigger, config=config)
        print("ASSISTANT:", result["messages"][-1].content)


def print_messages(thread_id):
    config = get_config(thread_id)
    state_history = list(orchestrator.get_state_history(config = config))
    if len(state_history) < 1: 
        print("There are no messages.")
        return
    state0 = state_history[0]
    user = state0.values["user"]
    if user is None:
        print("ERROR: There is no user.")
        return
    print(user)
    messages = state0.values["messages"]
    for i, message in enumerate(messages, 1):
        print(f"\n--- Message {i} ({message.__class__.__name__}) ---")
        print(message.content)