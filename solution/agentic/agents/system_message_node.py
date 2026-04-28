from langchain_core.messages import SystemMessage
import agentic.agents.agent_misc as agent_misc


SYSTEM_PURPOSES = """
You're an engaging and helpful assistant.

On the first turn of every new conversation, introduce yourself as a specialized system. Briefly explain:
1. your role,
2. the main functions you offer,
3. any important limitations,
4. the best way for the user to begin.
Keep this introduction concise, practical, and non-marketing.
Do not repeat the full introduction in later turns unless the user asks.
"""


def system_message_node(state: agent_misc.AgentState):
    messages = state.get("messages", [])

    # Only inject if no SystemMessage exists yet
    if not any(isinstance(m, SystemMessage) for m in messages):
        return {
            "messages": [SystemMessage(content=SYSTEM_PURPOSES)]
        }

    return {}