// ---------------------------------------------------------------------------
// Imports
// ---------------------------------------------------------------------------
import { useState, useEffect } from 'react';
import './App.css';

// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------
// Address of the FastAPI backend.
const API_URL = 'http://127.0.0.1:8000';

// Fetch the current todo list from the backend.
async function fetchTodos() {
  const response = await fetch(`${API_URL}/todos`);
  if (!response.ok) {
    throw new Error(`Server returned ${response.status}`);
  }
  return response.json();
}

// ---------------------------------------------------------------------------
// Components
// ---------------------------------------------------------------------------
// Main (and only) component: one input box, one output box.
// The text typed is sent to POST /chat, where Claude manages the todos.
function App() {
  // State: text in the input box, text in the output box, and a flag
  // that is true while waiting for the backend.
  const [input, setInput] = useState('');
  const [output, setOutput] = useState('');
  const [loading, setLoading] = useState(false);
  const [history, setHistory] = useState([]);
  const [todos, setTodos] = useState([]);

  // Load the list once, when the page first appears.
  useEffect(() => {
    fetchTodos()
      .then(setTodos)
      .catch(() => {}); // if the backend is down, just show an empty list
  }, []);


  // Runs when the form is submitted (Enter key or Send button):
  // sends the message to the backend and shows the reply or the error.
  async function handleSubmit(event) {
    event.preventDefault(); // stop the browser from reloading the page
    const message = input.trim();
    if (!message || loading) return;

    setLoading(true);
    setInput('');
    try {
      const response = await fetch(`${API_URL}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message, history }),
      });
      // fetch does not throw on 4xx/5xx, so check the status ourselves.
      if (!response.ok) {
        throw new Error(`Server returned ${response.status}`);
      }
      const data = await response.json();
      setOutput(data.reply);
      if (data.reply) {
        setHistory([
          ...history,
          { role: 'user', content: message },
          { role: 'assistant', content: data.reply },
        ]);
      }
    } catch (error) {
      setOutput(`Error: ${error.message}`);
    } finally {
      // Claude may have changed todos, so reload the list (even if the chat
      // request failed halfway). Keep the old list if this fails too.
      try {
        setTodos(await fetchTodos());
      } catch {
        // ignore
      }
      // Always re-enable the form, on success and on failure.
      setLoading(false);
    }
  }

  // What the component draws: title, the input form, and the output box.
  return (
    <div className="app">
      <div className="chat">
        <h1>Todo Chat</h1>
        <form className="chat-form" onSubmit={handleSubmit}>
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Type a command..."
            maxLength={2000}
            disabled={loading}
          />
          <button type="submit" disabled={loading}>
            {loading ? 'Sending...' : 'Send'}
          </button>
          <button
            type="button"
            className="secondary"
            onClick={() => {
              setHistory([]);
              setOutput('');
            }}
          >
            New chat
          </button>
        </form>
        <pre className="output">{output}</pre>
      </div>

      <aside className="todos">
        <h2>Todos ({todos.length})</h2>
        {todos.length === 0 ? (
          <p className="empty">No todos yet.</p>
        ) : (
          <ul>
            {todos.map((todo) => (
              <li key={todo.id} className={todo.done ? 'done' : ''}>
                <span className="mark">{todo.done ? '✓' : '○'}</span>
                <span className="title">{todo.title}</span>
                <span className="id">#{todo.id}</span>
              </li>
            ))}
          </ul>
        )}
      </aside>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Exports
// ---------------------------------------------------------------------------
export default App;
