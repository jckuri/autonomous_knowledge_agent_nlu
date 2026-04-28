import agentic.agents.agent_misc as agent_misc
import agentic.tools.tools as tools

from langchain_core.messages import HumanMessage, SystemMessage


def format_articles(articles):
    article_strings = [f"{a['title']}:\n{a['content']}" for a in articles]
    return "\n\n".join(article_strings)


def say_i_dont_know():
    messages = [
        SystemMessage(content="You are a support assistant."),
        HumanMessage(content="Say: I don't know based on the current knowledge base.")
    ]
    response = agent_misc.llm.invoke(messages)
    return {"messages": [response]}


def knowledge_node(state: agent_misc.AgentState):
    user_query = state["messages"][-1].content
    top_articles = tools.search_knowledge(user_query)
    if not top_articles:
        return say_i_dont_know()
    articles_string = format_articles(top_articles)
    SYSTEM_MESSAGE = """You are a support assistant.
Use only the provided knowledge base context.
If the answer is not supported by the context, say you do not know.
Be concise and accurate."""
    HUMAN_MESSAGE = f"""
USER QUESTION:
{user_query}

KNOWLEDGE BASE:
{articles_string}

Provide a clear, concise answer:
"""
    messages = [SystemMessage(content=(SYSTEM_MESSAGE)), HumanMessage(content=HUMAN_MESSAGE)]
    response = agent_misc.llm.invoke(messages)
    return {"messages": [response]}
