from fastapi.middleware.cors import CORSMiddleware
import sqlite3

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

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

@app.post("/chat", response_model=ChatResponse)
def chat(data: ChatRequest):
    with get_conn() as conn:
        count = conn.execute("SELECT COUNT(*) FROM todos").fetchone()[0]
    return ChatResponse(reply=f"You said: {data.message}\nYou have {count} todos.")


