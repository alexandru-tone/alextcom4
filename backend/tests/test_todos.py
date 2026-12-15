# Tests for the todo CRUD endpoints (POST/GET/PATCH/DELETE /todos).
# Each test gets its own empty database through the `client` fixture.


# Helper: create a todo through the API and return its JSON.
def create(client, title):
    response = client.post("/todos", json={"title": title})
    assert response.status_code == 201
    return response.json()


# ---------------------------------------------------------------- Create
# Creating a todo returns 201 and the new todo, not done, with id 1.
def test_create_todo(client):
    response = client.post("/todos", json={"title": "buy milk"})

    assert response.status_code == 201
    assert response.json() == {"id": 1, "title": "buy milk", "done": False}


# A body without a title is rejected by validation (422).
def test_create_todo_requires_title(client):
    response = client.post("/todos", json={})

    assert response.status_code == 422


# ---------------------------------------------------------------- Read
# With a fresh database the list is empty.
def test_list_is_empty_at_start(client):
    response = client.get("/todos")

    assert response.status_code == 200
    assert response.json() == []


# Todos come back in the order they were created.
def test_list_returns_todos_in_order(client):
    create(client, "first")
    create(client, "second")

    response = client.get("/todos")

    assert [t["title"] for t in response.json()] == ["first", "second"]


# ---------------------------------------------------------------- Update
# Sending only `done` changes done and leaves the title alone.
def test_update_done_keeps_title(client):
    todo = create(client, "buy milk")

    response = client.patch(f"/todos/{todo['id']}", json={"done": True})

    assert response.status_code == 200
    assert response.json() == {"id": todo["id"], "title": "buy milk", "done": True}


# Sending only `title` changes the title and leaves done alone.
def test_update_title_keeps_done(client):
    todo = create(client, "buy milk")
    client.patch(f"/todos/{todo['id']}", json={"done": True})

    response = client.patch(f"/todos/{todo['id']}", json={"title": "buy oat milk"})

    assert response.json()["title"] == "buy oat milk"
    assert response.json()["done"] is True


# A todo can be marked not done again.
def test_update_can_set_done_back_to_false(client):
    # Guards the "is not None" check: False must not be treated as "not sent".
    todo = create(client, "buy milk")
    client.patch(f"/todos/{todo['id']}", json={"done": True})

    response = client.patch(f"/todos/{todo['id']}", json={"done": False})

    assert response.json()["done"] is False


# Updating an id that does not exist gives 404.
def test_update_unknown_todo_returns_404(client):
    response = client.patch("/todos/99", json={"done": True})

    assert response.status_code == 404


# An id that is not a number is rejected by validation (422).
def test_update_with_non_integer_id_returns_422(client):
    response = client.patch("/todos/abc", json={"done": True})

    assert response.status_code == 422


# ---------------------------------------------------------------- Delete
# Deleting returns 204 (no body) and the todo is gone from the list.
def test_delete_todo(client):
    todo = create(client, "buy milk")

    response = client.delete(f"/todos/{todo['id']}")

    assert response.status_code == 204
    assert client.get("/todos").json() == []


# Deleting an id that does not exist gives 404.
def test_delete_unknown_todo_returns_404(client):
    response = client.delete("/todos/99")

    assert response.status_code == 404
