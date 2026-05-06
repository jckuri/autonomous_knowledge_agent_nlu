# Autonomous Knowledge Agent

**Autonomous Knowledge Agent (UDA-Hub)** is a multi-agent, LangGraph-powered system designed to automate and intelligently manage customer support workflows. Acting as a decision-making layer on top of existing support platforms, it interprets incoming tickets, routes them to specialized agents, retrieves knowledge when needed, and determines whether to resolve or escalate each case. The system integrates short-term and long-term memory to maintain context across interactions and improve decision-making over time, enabling scalable, context-aware, and adaptive support automation.

## Dependencies

* Ubuntu https://ubuntu.com/
* Conda https://anaconda.org/anaconda/conda
* git
* Python 3
* Jupyter Lab

## Installation

1. Create a local directory for your project and execute the command:

```
git clone https://github.com/jckuri/autonomous_knowledge_agent_nlu.git
```

2. `cd` into the project directory.

3. Install the dependencies:

```
python3 -m pip install -r requirements.txt
```

4. Execute the command `jupyter lab`.

5. Read the Jupyter notebook [03_agentic_app.ipynb](solution/03_agentic_app.ipynb). Run it and have your own experimental conversations with the agent.

## Testing

You can see the tests already done in this Jupyter notebook: [03_agentic_app.ipynb](solution/03_agentic_app.ipynb)


------------------------

## Multi-Agent Architecture Design

The system uses a Supervisor architecture. The route node acts as the central supervisor that receives the user message, identifies the intended action, and routes the request to the correct specialist agent.

![solution/graph.png](solution/graph.png)

### Agent Roles
* route: classifies the user request and selects the next agent.
* knowledge_search: retrieves relevant knowledge-base articles and generates grounded answers.
* experience_list: shows available experiences the user can reserve.
* experience_reserve: validates and reserves a selected experience.
* open_ticket_list: retrieves open support tickets of users.
* open_ticket_select: selects one active ticket for follow-up.
* open_ticket_resolve: updates ticket metadata and marks an issue as resolved.

### Information Flow

The workflow starts at __start__, moves to route, and then branches to one specialist node based on the detected intent. Each specialist performs one focused task, updates the graph state, returns a user-facing response, and terminates at __end__.

There are 2 multi-stage processes:
1. experience_list, experience_reserve
2. open_ticket_list, open_ticket_select, open_ticket_resolve

If the user is blocked 🚫, the route node goes to the end immediately. ⛔

### Input and Output Handling

The system handles knowledge questions, reservation requests, and ticket-management requests. Knowledge inputs return article-based answers; reservation inputs return available experiences or reservation confirmations; ticket inputs return ticket lists, selected ticket IDs, or resolution confirmations.


------------------------

## License

This project is developed as part of a Udacity program and is intended for educational purposes. You may use, modify, and share this code for personal and learning use. For commercial use or redistribution, please ensure compliance with Udacity’s terms and applicable licenses of any third-party dependencies.