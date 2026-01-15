
import React, { useState } from "react";
import { createRoot } from "react-dom/client";

function App() {
  const [msg, setMsg] = useState("");
  const [chat, setChat] = useState([]);

  async function send() {
    const res = await fetch("http://localhost:8000/chat-stream", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({ session_id:"demo", message: msg })
    });

    const reader = res.body.getReader();
    let text = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      text += new TextDecoder().decode(value);
      setChat(prev => [...prev.slice(0,-1), {role:"ai", text}]);
    }
    setMsg("");
  }

  async function upload(e) {
    const f = new FormData();
    f.append("file", e.target.files[0]);
    await fetch("http://localhost:8000/upload-pdf", {method:"POST", body:f});
    alert("PDF uploaded");
  }

  return (
    <div>
      <h3>GenUI Streaming Document Chat</h3>
      <input type="file" onChange={upload} /><br/>
      {chat.map((c,i)=>(<div key={i}><b>{c.role}:</b> {c.text}</div>))}
      <textarea value={msg} onChange={e=>setMsg(e.target.value)} />
      <br/>
      <button onClick={send}>Send</button>
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
