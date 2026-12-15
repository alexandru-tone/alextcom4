# Tests for POST /chat (the agent loop). Claude is replaced by a scripted fake
# (see fakes.py), so these tests are free, fast and always give the same result.
import anthropic
import httpx

import main
from fakes import final, tool_use_block, wants_tools


# ------------------------------------------------------------ Plain answers
# If Claude answers with text and asks for no tools, that text is the reply
# and Claude is called exactly once.
def test_chat_returns_text_when_no_tools_needed(client, fake_claude):
    fake = fake_claude(final("Hello!"))

    response = client.post("/chat", json={"message": "hi"})

    assert response.status_code == 200
    assert response.json() == {"reply": "Hello!"}
    assert len(fake.calls) == 1


# Every request to Claude carries the configured model, tools and system prompt.
def test_chat_sends_model_tools_and_system_prompt(client, fake_claude):
    fake = fake_claude(final("ok"))

    client.post("/chat", json={"message": "hi"})

    sent = fake.calls[0]
    assert sent["model"] == main.MODEL
    assert sent["tools"] == main.TOOLS
    assert sent["system"] == main.SYSTEM


# ------------------------------------------------------------ Running tools
# When Claude asks for create_todo, the todo really is created in the database.
def test_chat_runs_create_todo_tool(client, fake_claude):
    fake_claude(
        wants_tools(tool_use_block("t1", "create_todo", title="buy milk")),
        final("Added buy milk."),
    )

    response = client.post("/chat", json={"message": "add buy milk"})

    assert response.json() == {"reply": "Added buy milk."}
    titles = [t["title"] for t in client.get("/todos").json()]
    assert titles == ["buy milk"]


# The result of a tool is sent back to Claude as a tool_result message that
# refers to the same tool_use id.
def test_chat_sends_tool_result_back_to_claude(client, fake_claude):
    fake = fake_claude(
        wants_tools(tool_use_block("t1", "create_todo", title="buy milk")),
        final("Added."),
    )

    client.post("/chat", json={"message": "add buy milk"})

    # The second call must end with a user message holding the tool result.
    last = fake.calls[1]["messages"][-1]
    assert last["role"] == "user"
    result = last["content"][0]
    assert result["type"] == "tool_result"
    assert result["tool_use_id"] == "t1"
    assert "buy milk" in result["content"]


# Several tool calls in one turn are all run, and their results go back
# together in a single user message.
def test_chat_returns_all_tool_results_in_one_message(client, fake_claude):
    fake = fake_claude(
        wants_tools(
            tool_use_block("t1", "create_todo", title="buy milk"),
            tool_use_block("t2", "create_todo", title="call the dentist"),
        ),
        final("Added both."),
    )

    client.post("/chat", json={"message": "add two todos"})

    last = fake.calls[1]["messages"][-1]
    assert [r["tool_use_id"] for r in last["content"]] == ["t1", "t2"]
    assert len(client.get("/todos").json()) == 2


# update_todo and delete_todo also change the database, across several rounds.
def test_chat_runs_update_and_delete_tools(client, fake_claude):
    client.post("/todos", json={"title": "buy milk"})
    client.post("/todos", json={"title": "call the dentist"})
    fake_claude(
        wants_tools(tool_use_block("t1", "update_todo", id=1, done=True)),
        wants_tools(tool_use_block("t2", "delete_todo", id=2)),
        final("Done."),
    )

    client.post("/chat", json={"message": "finish milk, drop dentist"})

    todos = client.get("/todos").json()
    assert todos == [{"id": 1, "title": "buy milk", "done": True}]


# A failing tool (unknown id) does not crash the request: the error text is
# given to Claude, which can then explain it to the user.
def test_chat_reports_tool_errors_to_claude_instead_of_crashing(client, fake_claude):
    fake = fake_claude(
        wants_tools(tool_use_block("t1", "update_todo", id=99, done=True)),
        final("That todo does not exist."),
    )

    response = client.post("/chat", json={"message": "finish todo 99"})

    assert response.status_code == 200
    result = fake.calls[1]["messages"][-1]["content"][0]
    assert result["content"] == "Error: Todo not found"


# ------------------------------------------------------------ History
# The earlier messages are sent first, then the new message.
def test_chat_sends_history_before_the_new_message(client, fake_claude):
    fake = fake_claude(final("ok"))
    history = [
        {"role": "user", "content": "add buy milk"},
        {"role": "assistant", "content": "Added."},
    ]

    client.post("/chat", json={"message": "mark it done", "history": history})

    assert fake.calls[0]["messages"] == history + [
        {"role": "user", "content": "mark it done"}
    ]


# Only the last 20 history messages are sent, to bound cost and request size.
def test_chat_keeps_only_the_last_20_history_messages(client, fake_claude):
    fake = fake_claude(final("ok"))
    history = [
        {"role": "user" if i % 2 == 0 else "assistant", "content": f"m{i}"}
        for i in range(30)
    ]

    client.post("/chat", json={"message": "new", "history": history})

    sent = fake.calls[0]["messages"]
    assert len(sent) == 21
    assert sent[0]["content"] == "m10"
    assert sent[-1]["content"] == "new"


# A history message with a role other than user/assistant is rejected (422)
# before Claude is ever called.
def test_chat_rejects_unknown_history_role(client, fake_claude):
    fake = fake_claude(final("ok"))
    history = [{"role": "robot", "content": "beep"}]

    response = client.post("/chat", json={"message": "hi", "history": history})

    assert response.status_code == 422
    assert fake.calls == []  # Claude was never called


# ------------------------------------------------------------ Limits and errors
# If Claude keeps asking for tools, the loop gives up after 10 rounds.
def test_chat_stops_after_10_tool_rounds(client, fake_claude):
    fake = fake_claude(
        *[wants_tools(tool_use_block(f"t{i}", "list_todos")) for i in range(10)]
    )

    response = client.post("/chat", json={"message": "loop forever"})

    assert response.json() == {"reply": "I stopped after too many steps."}
    assert len(fake.calls) == 10


# If the Claude API itself fails, the endpoint answers 502 with a clear message.
def test_chat_returns_502_when_claude_api_fails(client, fake_claude):
    error = anthropic.APIConnectionError(
        request=httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    )
    fake_claude(error)

    response = client.post("/chat", json={"message": "hi"})

    assert response.status_code == 502
    assert "Claude API error" in response.json()["detail"]
