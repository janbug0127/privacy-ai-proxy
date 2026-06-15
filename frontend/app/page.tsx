'use client';

import { useState, useEffect, ChangeEvent } from 'react';

// Centralized API configuration that falls back to your live Render instance
const BACKEND_URL = process.env.NEXT_PUBLIC_API_URL || 'https://privacy-ai-proxy-backend.onrender.com';

export default function Home() {
  const [messages, setMessages] = useState<{ role: 'user' | 'ai'; text: string }[]>([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState('No document parsed');

  useEffect(() => {
    async function loadHistory() {
      try {
        const response = await fetch(`${BACKEND_URL}/api/history?session_id=default_session`);
        if (response.ok) {
          const historyData = await response.json();
          setMessages(historyData);
        }
      } catch (err) {
        console.error('Failed to load history:', err);
      }
    }
    loadHistory();
  }, []);

  // --- UPLOAD DOCUMENT FILE EVENT HANDLER ---
  const handleFileUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    if (!e.target.files || e.target.files.length === 0) return;
    const file = e.target.files[0];
    
    setUploadStatus('Processing vectors...');
    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await fetch(`${BACKEND_URL}/api/upload`, {
        method: 'POST',
        body: formData,
      });
      const data = await response.json();
      if (data.status === 'success') {
        setUploadStatus(`Indexed: ${data.filename} (${data.chunks_indexed} blocks)`);
      } else {
        setUploadStatus('Upload calculation failed.');
      }
    } catch (err) {
      console.error(err);
      setUploadStatus('Network connection error.');
    }
  };

  const handleSend = async () => {
    if (!input.trim() || isLoading) return;

    const userPrompt = input;
    setInput('');
    setIsLoading(true);

    setMessages((prev) => [...prev, { role: 'user', text: userPrompt }]);
    setMessages((prev) => [...prev, { role: 'ai', text: '' }]);

    try {
      const response = await fetch(`${BACKEND_URL}/api/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: userPrompt, session_id: 'default_session' }),
      });

      if (!response.body) throw new Error('ReadableStream missing.');

      const reader = response.body.getReader();
      const decoder = new TextDecoder();

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value, { stream: true });

        setMessages((prev) => {
          const updated = [...prev];
          const lastIndex = updated.length - 1;
          updated[lastIndex] = { role: 'ai', text: updated[lastIndex].text + chunk };
          return updated;
        });
      }
    } catch (error) {
      console.error('Streaming error:', error);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <main className="flex flex-col h-screen w-screen bg-slate-900 text-white max-w-4xl mx-auto p-4">
      {/* Expanded Header with Upload Operations Control Bar */}
      <div className="border-b border-slate-700 pb-3 mb-4 flex justify-between items-center">
        <div>
          <h1 className="text-xl font-bold">🛡️ Private AI Cloud Gateway</h1>
          <p className="text-xs text-slate-400">SQLite History + ChromaDB Vector RAG + Groq Engine Active</p>
        </div>
        
        {/* Local Vector RAG File Upload Controller */}
        <div className="flex flex-col items-end gap-1">
          <label className="cursor-pointer bg-slate-800 hover:bg-slate-700 text-xs px-3 py-1.5 rounded-md border border-slate-600 font-semibold transition-colors">
            📁 Inspect Local File (.txt, .pdf)
            <input type="file" accept=".txt, .pdf" onChange={handleFileUpload} className="hidden" />
          </label>
          <span className="text-[10px] text-slate-400 tracking-wide font-mono">{uploadStatus}</span>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto space-y-4 pr-2">
        {messages.map((msg, i) => (
          <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div className={`max-w-2xl px-4 py-2 rounded-xl text-sm whitespace-pre-wrap ${msg.role === 'user' ? 'bg-blue-600' : 'bg-slate-800 border border-slate-700'}`}>
              <span className="block text-[10px] font-semibold text-slate-400 mb-1">
                {msg.role === 'user' ? 'YOU' : 'SHIELDED CLOUD MODEL'}
              </span>
              {msg.text}
            </div>
          </div>
        ))}
      </div>

      <div className="flex gap-2 pt-4">
        <input
          type="text"
          className="flex-1 bg-slate-800 border border-slate-700 rounded-lg px-4 py-2 text-sm focus:outline-none focus:border-blue-500"
          placeholder="Ask a question about your uploaded context safely..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleSend()}
        />
        <button
          onClick={handleSend}
          disabled={isLoading}
          className="bg-blue-600 hover:bg-blue-700 disabled:bg-slate-700 px-4 py-2 rounded-lg text-sm font-semibold transition-colors"
        >
          Send
        </button>
      </div>
    </main>
  );
}