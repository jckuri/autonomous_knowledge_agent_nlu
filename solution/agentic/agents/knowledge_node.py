import agentic.agents.agent_misc as agent_misc
import agentic.tools.tools as tools

from langchain_core.messages import HumanMessage, SystemMessage

from pydantic import BaseModel
from pydantic import Field


class KnowledgeAnswer(BaseModel):
    answer: str = Field(description = "The answer for the user's question. If you don't know, leave this field empty.")
    confidence_score: float = Field(description = "The confidence score is a number between 0 and 1 that tells how confident the agent is about its answer.")
    do_you_know: bool = Field(description = "Do you know the answer for the user's question? Yes or no? If the confidence_score is below 0.25, you don't know.")


def format_articles(articles):
    article_strings = [f"{a['title']}:\n{a['content']}" for a in articles]
    return "\n\n".join(article_strings)


class RelevantQuestion(BaseModel):
    is_relevant: bool = Field(description = "Is the user's question relevant or related to a travel agency? Yes or no?")


def is_the_user_questions_relevant(user_query):
    messages = [
        SystemMessage(content="You are a support assistant."),
        HumanMessage(content=f"User question: {user_query}")
    ]
    structured_llm = agent_misc.llm.with_structured_output(RelevantQuestion)
    response = structured_llm.invoke(messages)
    return response.is_relevant


def unknown_answer(state: agent_misc.AgentState, user_query: str, ticket_id: str):
    is_relevant = is_the_user_questions_relevant(user_query)
    response = f"Based on the current knowledge base, I don't know the answer.\nIs the user's question relevant to CultPass? {is_relevant}"
    message_id = tools.write_message_in_thread(ticket_id, message = response, message_role = "ai")
    status = "open" if is_relevant else "closed"
    tools.update_summary_and_tags_of_ticket(ticket_id, status)
    return {"messages": [response]}


def knowledge_search_node(state: agent_misc.AgentState):
    user_query = state["messages"][-1].content
    user = state["user"]
    ticket_id = tools.write_first_message_in_thread(external_user_id = user['user_id'], message = user_query, message_role = "user")    
    top_articles = tools.search_knowledge(user_query)
    if not top_articles:
        return unknown_answer(state, user_query, ticket_id)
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
    structured_llm = agent_misc.llm.with_structured_output(KnowledgeAnswer)
    messages = [SystemMessage(content=(SYSTEM_MESSAGE)), HumanMessage(content=HUMAN_MESSAGE)]
    answer = structured_llm.invoke(messages)
    if answer.do_you_know:
        response = f'{answer.answer}\n(Confidence level: {answer.confidence_score * 100:.1f}%)'
        message_id = tools.write_message_in_thread(ticket_id, message = response, message_role = "ai")
        tools.update_summary_and_tags_of_ticket(ticket_id, status = "closed")
        return {"messages": [response]}
    else:
        return unknown_answer(state, user_query, ticket_id)
