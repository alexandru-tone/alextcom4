# alextcom4: Todo Chat

A small learning project: a browser chatbot that manages a list of todos. You type a command in plain text (for example, "add buy milk and mark the dentist one as done"), and a Claude-powered agent creates, lists, updates or deletes todos for you.

- **Backend:** FastAPI + SQLite + the Anthropic Python SDK (tool use)
- **Frontend:** React + Vite (one input box, one output box)

```
alextcom4/
  backend/    FastAPI app (main.py), SQLite database, requirements.txt
  frontend/   React + Vite app (src/App.jsx)
```

## How it works

1. The React app sends the text you typed to `POST /chat`.
2. The backend sends it to Claude together with four tools: `list_todos`, `create_todo`, `update_todo`, `delete_todo`.
3. Claude decides which tools to call. The backend runs them against SQLite and sends the results back to Claude.
4. This repeats until Claude answers in plain text, which is shown in the output box.

The todos can also be used directly through a normal REST API (see below).

## Requirements

- Python 3.12
- Node.js 22
- A Claude Console account with credits (see **Authentication**)

## Setup and run

You need two terminals.

**Backend** (http://127.0.0.1:8000):

```bash
cd backend
python3 -m venv .venv          # first time only
source .venv/bin/activate
pip install -r requirements.txt  # first time only
uvicorn main:app --reload
```

**Frontend** (http://127.0.0.1:5173):

```bash
cd frontend
npm install                    # first time only
npm run dev
```

Open http://127.0.0.1:5173 and type a command. Use `127.0.0.1`, not `localhost`: the backend allows both origins, but the dev server is configured for `127.0.0.1`.

## Authentication

The backend calls Claude through `anthropic.Anthropic()`, which finds credentials by itself. Use one of these:

- **Sign in (recommended on your own machine):** run `ant auth login` once. No key to manage.
- **API key:** create one in the Claude Console (Settings → API Keys) and put it in `backend/.env`:

  ```
  ANTHROPIC_API_KEY=sk-ant-...
  ```

`.env` is in `.gitignore`. Never commit a key or put it in the frontend code. Usage is billed to your Console organization, so it needs credits.

## API

Interactive docs: http://127.0.0.1:8000/docs

| Method | Path | Description |
|---|---|---|
| GET | `/` | Health check |
| POST | `/todos` | Create a todo (`{"title": "..."}`) |
| GET | `/todos` | List all todos |
| PATCH | `/todos/{id}` | Update `title` and/or `done` |
| DELETE | `/todos/{id}` | Delete a todo |
| POST | `/chat` | Send a text command to the agent (`{"message": "..."}`) |

## Notes

- Todos are stored in `backend/todos.db` (created on first start, ignored by git).
- Each chat message starts a new conversation, so Claude does not remember earlier messages.
- The model is set by `MODEL` in `backend/main.py`.

## Possible next steps

- Keep conversation history between messages
- Show the live todo list next to the chat
- Style the UI
- Add tests for the CRUD endpoints
