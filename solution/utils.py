# reset_udahub.py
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


def chat_interface(agent:CompiledStateGraph, user_id:str, thread_id:str):
    user = tools.get_user(user_id)
    if user is None:
        print(f'ERROR: User ID not found: {user_id}')
        return
    print(f'Welcome {user["full_name"]}.')
    #print(f'thread_id={thread_id}')
    messages = [SystemMessage(content = f"thread_id: {thread_id}")]
    while True:
        user_input = input("User: ")
        if user_input.lower() in ["quit", "exit", "q"]:
            print("Assistant: Goodbye!")
            break
        messages = [HumanMessage(content=user_input)]
        trigger = {"messages": messages, "user": user}
        config = get_config(thread_id)        
        result = agent.invoke(input=trigger, config=config)
        print("Assistant:", result["messages"][-1].content)