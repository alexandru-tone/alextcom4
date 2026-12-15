# ---------------------------------------------------------------------------
# Imports
# ---------------------------------------------------------------------------
import json
import sqlite3

import anthropic
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException

from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Literal

# ---------------------------------------------------------------------------
# Claude client configuration
# ---------------------------------------------------------------------------
# Load variables from a local .env file, if there is one (optional).
load_dotenv()

# No arguments: the SDK finds credentials by itself, either from the
# ANTHROPIC_API_KEY environment variable or from `ant auth login`.
client = anthropic.Anthropic()

# Model used by the /chat agent.
MODEL = "claude-haiku-5-5"


# ---------------------------------------------------------------------------
# Database configuration
# ---------------------------------------------------------------------------
# SQLite database file, created next to main.py (ignored by git).
DB_PATH = "todos.db"


# Open a new SQLite connection. Rows can be read by column name.
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# Create the todos table if it does not exist yet (safe to run on every start).
def init_db():
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0
            )
            """
        )


init_db()


# ---------------------------------------------------------------------------
# FastAPI app and CORS
# ---------------------------------------------------------------------------
app = FastAPI()

# Allow the React dev server to call this API from the browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Data models (Pydantic): validate incoming and outgoing JSON
# ---------------------------------------------------------------------------
# Body for creating a todo: only a title is needed.
class TodoCreate(BaseModel):
    title: str


# Body for updating a todo: every field is optional (partial update).
class TodoUpdate(BaseModel):
    title: str | None = None
    done: bool | None = None


# A todo as stored and returned by the API.
class Todo(BaseModel):
    id: int
    title: str
    done: bool = False


# One earlier message in the conversation.
class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


# Body of POST /chat: the new text typed by the user, plus the conversation so far.
class ChatRequest(BaseModel):
    message: str
    history: list[ChatMessage] = []


# Response of POST /chat: the text shown in the output box.
class ChatResponse(BaseModel):
    reply: str


# ---------------------------------------------------------------------------
# Agent configuration: tools Claude can call, and its instructions
# ---------------------------------------------------------------------------
# Tool definitions sent to Claude. Each has a name, a description that tells
# Claude when to use it, and a JSON Schema for its inputs.
TOOLS = [
    {
        "name": "list_todos",
        "description": "List all todos with their id, title and done status.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "create_todo",
        "description": "Create a new todo.",
        "input_schema": {
            "type": "object",
            "properties": {"title": {"type": "string"}},
            "required": ["title"],
        },
    },
    {
        "name": "update_todo",
        "description": "Change the title and/or done status of a todo, by id.",
        "input_schema": {
            "type": "object",
            "properties": {
                "id": {"type": "integer"},
                "title": {"type": "string"},
                "done": {"type": "boolean"},
            },
            "required": ["id"],
        },
    },
    {
        "name": "delete_todo",
        "description": "Delete a todo by id.",
        "input_schema": {
            "type": "object",
            "properties": {"id": {"type": "integer"}},
            "required": ["id"],
        },
    },
]

# System prompt: standing instructions for Claude on every request.
SYSTEM = (
    "You manage the user's todo list using the provided tools. "
    "Todos are referred to by id, so call list_todos first when the user "
    "names a todo by its title. "
    "The list can change at any time, so earlier messages in the conversation "
    "may be out of date: call list_todos again before acting on a todo or "
    "answering questions about the list. "
    "Never say you created, updated or deleted something unless you called "
    "the matching tool in this turn and it succeeded. "
    "If a request is ambiguous (for example 'the first one' with no earlier "
    "context, or a title that matches several todos), do not guess: ask a "
    "short clarifying question and change nothing until the user answers. "
    "Keep replies short."
)


# Convert a database row into a Todo model (SQLite stores done as 0/1).
def row_to_todo(row) -> Todo:
    return Todo(id=row["id"], title=row["title"], done=bool(row["done"]))


# ---------------------------------------------------------------------------
# REST endpoints: health check and CRUD for todos
# ---------------------------------------------------------------------------
# GET / : simple health check.
@app.get("/")
def root():
    return {"message": "hello"}


# POST /todos : Create a todo and return it (HTTP 201).
@app.post("/todos", response_model=Todo, status_code=201)
def create_todo(data: TodoCreate):
    with get_conn() as conn:
        cur = conn.execute("INSERT INTO todos (title) VALUES (?)", (data.title,))
        row = conn.execute("SELECT * from TODOS where id = ?", (cur.lastrowid,)).fetchone()
    return row_to_todo(row)


# GET /todos : Read all todos, ordered by id.
@app.get("/todos", response_model=list[Todo])
def list_todos():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM todos ORDER BY id").fetchall()
    return [row_to_todo(r) for r in rows]


# PATCH /todos/{todo_id} : Update only the fields that were sent; 404 if the id is unknown.
@app.patch("/todos/{todo_id}", response_model=Todo)
def update_todo(todo_id: int, data: TodoUpdate):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM todos WHERE id = ?",
(todo_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Todo not found")

        # Keep the old value for any field the client did not send.
        title = data.title if data.title is not None else row["title"]
        done = int(data.done) if data.done is not None else row["done"]

        conn.execute(
            "UPDATE todos SET title = ?, done = ? WHERE id = ?",
            (title, done, todo_id),
        )
        row = conn.execute("SELECT * FROM todos WHERE id = ?",
(todo_id,)).fetchone()
    return row_to_todo(row)


# DELETE /todos/{todo_id} : Delete a todo (HTTP 204, no body); 404 if the id is unknown.
@app.delete("/todos/{todo_id}", status_code=204)
def delete_todo(todo_id: int):
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Todo not found")


# ---------------------------------------------------------------------------
# Agent: tool execution and the /chat endpoint
# ---------------------------------------------------------------------------
# Run one tool requested by Claude and return the result as text.
# It reuses the CRUD functions above; errors are returned as text so that
# Claude can read them and recover instead of crashing the request.
def run_tool(name: str, args: dict) -> str:
    try:
        if name == "list_todos":
            result = [t.model_dump() for t in list_todos()]
        elif name == "create_todo":
            result = create_todo(TodoCreate(title=args["title"])).model_dump()
        elif name == "update_todo":
            result = update_todo(
                args["id"], TodoUpdate(title=args.get("title"), done=args.get("done"))
            ).model_dump()
        elif name == "delete_todo":
            delete_todo(args["id"])
            result = {"deleted": args["id"]}
        else:
            return f"Error: unknown tool {name}"
        return json.dumps(result)
    except HTTPException as e:
        return f"Error: {e.detail}"


# POST /chat : the agent loop. Send the user's text to Claude; while Claude
# asks for tools, run them and send back the results; return its final text.
@app.post("/chat", response_model=ChatResponse)
def chat(data: ChatRequest):
    # Keep only the last 20 earlier messages so cost and request size stay bounded.
    past = [m.model_dump() for m in data.history[-20:]]
    messages = past + [{"role": "user", "content": data.message}]

    try:
        for _ in range(10):  # safety limit on tool rounds
            response = client.messages.create(
                model=MODEL,
                max_tokens=1024,
                system=SYSTEM,
                tools=TOOLS,
                messages=messages,
            )

            # Claude is done: return its text answer.
            if response.stop_reason != "tool_use":
                text = "".join(b.text for b in response.content if b.type ==
"text")
                return ChatResponse(reply=text)

            # Claude wants tools: keep its message, run each requested tool,
            # then send all the results back in one user message.
            messages.append({"role": "assistant", "content": response.content})

            results = []
            for block in response.content:
                if block.type == "tool_use":
                    results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": run_tool(block.name, block.input),
                    })
            messages.append({"role": "user", "content": results})
    except anthropic.APIError as e:
        raise HTTPException(status_code=502, detail=f"Claude API error: {e}")

    return ChatResponse(reply="I stopped after too many steps.")
