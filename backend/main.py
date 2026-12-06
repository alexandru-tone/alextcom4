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

@app.patch("/todos/{todo_id}", response_model=Todo)
def update_todo(todo_id: int, data: TodoUpdate):
    for todo in todos:
        if todo.id ==todo_id:
            if data.title is not None:
                todo.title = data.title
            if data.done is not None:
                todo.done = data.done
            return todo
    raise HTTPException(status_code=404, detail="Todo not found")

@app.delete("/todos/{todo_id}", status_code=204)
def delete_todo(todo_id: int):
    for i, todo in enumerate(todos):
        if todo.id == todo_id:
            todos.pop(i)
            return
    raise HTTPException(status_code=404, detail="Todo no found")

