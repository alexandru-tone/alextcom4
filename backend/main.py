import json
import sqlite3

import anthropic
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException

from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-haiku-5-5"


DB_PATH = "todos.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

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

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class TodoCreate(BaseModel):
    title: str

class TodoUpdate(BaseModel):
    title: str | None = None
    done: bool | None = None

class Todo(BaseModel):
    id: int
    title: str
    done: bool = False

class ChatRequest(BaseModel):
      message: str

class ChatResponse(BaseModel):
    reply: str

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

SYSTEM = (
    "You manage the user's todo list using the provided tools. "
    "Todos are referred to by id, so call list_todos first when the user "
    "names a todo by its title. Keep replies short."
)


def row_to_todo(row) -> Todo:
    return Todo(id=row["id"], title=row["title"], done=bool(row["done"]))

@app.get("/")
def root():
    return {"message": "hello"}

@app.post("/todos", response_model=Todo, status_code=201)
def create_todo(data: TodoCreate):
    with get_conn() as conn:
        cur = conn.execute("INSERT INTO todos (title) VALUES (?)", (data.title,))
        row = conn.execute("SELECT * from TODOS where id = ?", (cur.lastrowid,)).fetchone()
    return row_to_todo(row)

@app.get("/todos", response_model=list[Todo])
def list_todos():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM todos ORDER BY id").fetchall()
    return [row_to_todo(r) for r in rows]

@app.patch("/todos/{todo_id}", response_model=Todo)
def update_todo(todo_id: int, data: TodoUpdate):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM todos WHERE id = ?",
(todo_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Todo not found")

        title = data.title if data.title is not None else row["title"]
        done = int(data.done) if data.done is not None else row["done"]

        conn.execute(
            "UPDATE todos SET title = ?, done = ? WHERE id = ?",
            (title, done, todo_id),
        )
        row = conn.execute("SELECT * FROM todos WHERE id = ?",
(todo_id,)).fetchone()
    return row_to_todo(row)

@app.delete("/todos/{todo_id}", status_code=204)
def delete_todo(todo_id: int):
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Todo not found")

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


@app.post("/chat", response_model=ChatResponse)
def chat(data: ChatRequest):
    messages = [{"role": "user", "content": data.message}]

    try:
        for _ in range(10):  # safety limit on tool rounds
            response = client.messages.create(
                model=MODEL,
                max_tokens=1024,
                system=SYSTEM,
                tools=TOOLS,
                messages=messages,
            )

            if response.stop_reason != "tool_use":
                text = "".join(b.text for b in response.content if b.type ==
"text")
                return ChatResponse(reply=text)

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



