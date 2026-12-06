import { useState } from 'react';

function App() {
  const [input, setInput] = useState('');
  const [output, setOutput] = useState('');

  function handleSubmit(event) {
    event.preventDefault();
    if (!input.trim()) return;
    setOutput(`You typed: ${input}`);
    setInput('');
  }

  return (
    <div>
      <h1>Todo Chat</h1>
      <form onSubmit={handleSubmit}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Type a command..."
        />
        <button type="submit">Send</button>
      </form>
      <pre>{output}</pre>
    </div>
  );
}

export default App;
