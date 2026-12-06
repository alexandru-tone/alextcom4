from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()

class TodoCreate(BaseModel):
    title: str

class TodoUpdate(BaseModel):
    title: str | None = None
    done: bool | None = None

class Todo(BaseModel):
    id: int
    title: str
    done: bool = False

todos: list[Todo] = []
next_id = 1 

@app.get("/")
def root():
    return {"message": "hello"}

@app.post("/todos", response_model=Todo, status_code=201)
def create_todo(data: TodoCreate):
    global next_id
    todo = Todo(id=next_id, title=data.title)
    next_id += 1
    todos.append(todo)
    return todo

@app.get("/todos", response_model=list[Todo])
def list_todos():
    return todos

