# Buddy Bot

A Streamlit AI chatbot with login, conversation history, web search, calculator, stock-price lookup, and read-only MySQL query tools.

## Features

- User login
- Multiple saved chat conversations
- Groq-powered LangGraph chatbot
- DuckDuckGo web search
- Basic calculator
- Stock-price lookup
- SQL queries against a MySQL database
- Read-only SQL validation

## Requirements

- Python 3.10 or newer
- MySQL server
- A Groq API key
- An Alpha Vantage API key for stock prices

## Installation

```bash
python -m venv myenv
myenv\Scripts\activate
pip install -r requirements.txt
```

## Configuration

Create a `.env` file in the project root:

```env
GROQ_API_KEY=your_groq_api_key
DB_PASSWORD=your_mysql_password
APP_USERNAME=your_login_username
APP_PASSWORD=your_login_password
```

Alternatively, configure the same values under Streamlit secrets in `.streamlit/secrets.toml`:

```toml
DB_PASSWORD = "your_mysql_password"
APP_USERNAME = "your_login_username"
APP_PASSWORD = "your_login_password"
GROQ_API_KEY = "your_groq_api_key"
```

Create the following MySQL databases:

- `chatbot` - stores LangGraph conversation checkpoints
- `product_assistant_db` - contains the tables queried by the SQL tool

Update MySQL connection details in `chatbot_backend.py` if they differ from `localhost`, port `3306`, or user `root`.

## Run the application

```bash
streamlit run front_end.py
```

Open the local URL shown by Streamlit in your browser.

## Run tests

```bash
python -m unittest tests/test_sql_agent.py
```

## Project structure

```text
chatbot_backend.py  LangGraph chatbot and tools
front_end.py        Streamlit user interface
login.py            Login page
sql_agent/          SQL schema, generation, and validation
tests/              Unit tests
```
