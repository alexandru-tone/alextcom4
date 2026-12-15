# Helper: create a todo through the API and return its JSON.
def create(client, title):
    response = client.post("/todos", json={"title": title})
    assert response.status_code == 201
    return response.json()


# ---------------------------------------------------------------- Create
def test_create_todo(client):
    response = client.post("/todos", json={"title": "buy milk"})

    assert response.status_code == 201
    assert response.json() == {"id": 1, "title": "buy milk", "done": False}


def test_create_todo_requires_title(client):
    response = client.post("/todos", json={})

    assert response.status_code == 422


# ---------------------------------------------------------------- Read
def test_list_is_empty_at_start(client):
    response = client.get("/todos")

    assert response.status_code == 200
    assert response.json() == []


def test_list_returns_todos_in_order(client):
    create(client, "first")
    create(client, "second")

    response = client.get("/todos")

    assert [t["title"] for t in response.json()] == ["first", "second"]


# ---------------------------------------------------------------- Update
def test_update_done_keeps_title(client):
    todo = create(client, "buy milk")

    response = client.patch(f"/todos/{todo['id']}", json={"done": True})

    assert response.status_code == 200
    assert response.json() == {"id": todo["id"], "title": "buy milk", "done":
True}


def test_update_title_keeps_done(client):
    todo = create(client, "buy milk")
    client.patch(f"/todos/{todo['id']}", json={"done": True})

    response = client.patch(f"/todos/{todo['id']}", json={"title": "buy oat milk"})

    assert response.json()["title"] == "buy oat milk"
    assert response.json()["done"] is True


def test_update_can_set_done_back_to_false(client):
    # Guards the "is not None" check: False must not be treated as "not sent".
    todo = create(client, "buy milk")
    client.patch(f"/todos/{todo['id']}", json={"done": True})

    response = client.patch(f"/todos/{todo['id']}", json={"done": False})

    assert response.json()["done"] is False


def test_update_unknown_todo_returns_404(client):
    response = client.patch("/todos/99", json={"done": True})

    assert response.status_code == 404


def test_update_with_non_integer_id_returns_422(client):
    response = client.patch("/todos/abc", json={"done": True})

    assert response.status_code == 422


# ---------------------------------------------------------------- Delete
def test_delete_todo(client):
    todo = create(client, "buy milk")

    response = client.delete(f"/todos/{todo['id']}")

    assert response.status_code == 204
    assert client.get("/todos").json() == []


def test_delete_unknown_todo_returns_404(client):
    response = client.delete("/todos/99")

    assert response.status_code == 404
