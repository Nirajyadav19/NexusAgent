from langgraph.graph import StateGraph, START
from typing import TypedDict, Annotated
from langchain_core.messages import BaseMessage
from langchain_groq import ChatGroq
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_community.tools import DuckDuckGoSearchRun
from langchain_core.tools import tool
from dotenv import load_dotenv
import os
import streamlit as st
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from langgraph.checkpoint.mysql.pymysql import PyMySQLSaver
import pymysql
from sqlalchemy.engine import URL
import requests

from sql_agent.data_schema import get_database_schema
from sql_agent.query_generator import query_generator

load_dotenv()

# -------------------
# 1. LLM
# -------------------
llm = ChatGroq(
    model="openai/gpt-oss-20b"
)

# -------------------
# 2. Tools
# -------------------
# Tools
search_tool = DuckDuckGoSearchRun(region="us-en")

@tool
def calculator(first_num: float, second_num: float, operation: str) -> dict:
    """
    Perform a basic arithmetic operation on two numbers.
    Supported operations: add, sub, mul, div
    """
    try:
        if operation == "add":
            result = first_num + second_num
        elif operation == "sub":
            result = first_num - second_num
        elif operation == "mul":
            result = first_num * second_num
        elif operation == "div":
            if second_num == 0:
                return {"error": "Division by zero is not allowed"}
            result = first_num / second_num
        else:
            return {"error": f"Unsupported operation '{operation}'"}
        
        return {"first_num": first_num, "second_num": second_num, "operation": operation, "result": result}
    except Exception as e:
        return {"error": str(e)}

@tool
def get_stock_price(symbol: str) -> dict:
    """
    Fetch latest stock price for a given symbol (e.g. 'AAPL', 'TSLA') 
    using Alpha Vantage with API key in the URL.
    """
    url = f"https://www.alphavantage.co/query?function=GLOBAL_QUOTE&symbol={symbol}&apikey=C9PE94QUEW9VWGFM"
    r = requests.get(url)
    return r.json()

@tool
def get_answers_from_db(question: str) -> dict:
    """
    Generate a read-only SQL query from the database schema and return its results.
    """
    database_name = "product_assistant_db"
    password = os.getenv("DB_PASSWORD") or st.secrets["DB_PASSWORD"]
    schema = get_database_schema(database_name, password)
    query = query_generator(question, schema)

    conn = pymysql.connect(
        host="localhost",
        user="root",
        password=password,
        database=database_name,
        port=3306,
        autocommit=False,
    )

    try:
        with conn.cursor() as cursor:
            cursor.execute("START TRANSACTION READ ONLY")
            cursor.execute(query)
            result = cursor.fetchall()
            return {"result": result}
    finally:
        try:
            conn.rollback()
        finally:
            conn.close()

tools = [search_tool, get_stock_price, calculator, get_answers_from_db]
llm_with_tools = llm.bind_tools(tools)

# -------------------
# 3. State
# -------------------
class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]

# -------------------
# 4. Nodes
# -------------------
def chat_node(state: ChatState):
    """LLM node that may answer or request a tool call."""
    messages = state["messages"]
    response = llm_with_tools.invoke(messages)
    return {"messages": [response]}

tool_node = ToolNode(tools)

# -------------------
# 5. MySQL Connection
# -------------------
@st.cache_resource
def get_database_resources():

    password = os.getenv("DB_PASSWORD") or st.secrets["DB_PASSWORD"]

    # SQLAlchemy connection
    DATABASE_URL = URL.create(
        drivername="mysql+pymysql",
        username="root",
        password=password,
        host="localhost",
        port=3306,
        database="chatbot"
    )

    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True
    )

    SessionLocal = sessionmaker(
        bind=engine
    )

    # LangGraph Checkpointer connection
    conn = pymysql.connect(
        host="localhost",
        user="root",
        password=password,
        database="chatbot",
        port=3306,
        autocommit=True
    )

    checkpointer = PyMySQLSaver(conn)
    checkpointer.setup()

    return engine, SessionLocal, checkpointer, conn


engine, SessionLocal, checkpointer, checkpoint_conn = (
    get_database_resources()
)


# -------------------
# 6. Graph
# -------------------
graph = StateGraph(ChatState)
graph.add_node("chat_node", chat_node)
graph.add_node("tools", tool_node)

graph.add_edge(START, "chat_node")

graph.add_conditional_edges("chat_node",tools_condition)
graph.add_edge('tools', 'chat_node')

chatbot = graph.compile(checkpointer=checkpointer)

# -------------------
# 7. Helper
# -------------------
def retrieve_all_threads():
    all_threads = set()
    for checkpoint in checkpointer.list(None):
        all_threads.add(checkpoint.config["configurable"]["thread_id"])
    return list(all_threads)