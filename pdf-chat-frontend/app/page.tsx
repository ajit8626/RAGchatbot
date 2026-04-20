"use client";

import { useEffect, useState } from "react";

export default function Home() {
  const [messages, setMessages] = useState<any[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [pdfs, setPdfs] = useState<string[]>([]);
  const [uploading, setUploading] = useState(false);

  // ✅ Fetch PDFs
  const fetchPDFs = async () => {
    try {
      const res = await fetch("http://localhost:8000/list-pdfs");
      const data = await res.json();
      setPdfs(data.files);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    fetchPDFs();
  }, []);

  // ✅ Send message
  const sendMessage = async () => {
    if (!input || loading) return;

    setLoading(true);

    const newMessages = [...messages, { role: "user", content: input }];
    setMessages(newMessages);
    setInput("");

    const res = await fetch("http://localhost:8000/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ question: input }),
    });

    const data = await res.json();

    setMessages([...newMessages, { role: "assistant", content: data.answer }]);

    setLoading(false);
  };

  // ✅ Upload PDF
  const uploadPDF = async (file: File) => {
    setUploading(true);

    const formData = new FormData();
    formData.append("file", file);

    await fetch("http://localhost:8000/upload-pdf", {
      method: "POST",
      body: formData,
    });

    setUploading(false);
    fetchPDFs();
  };

  // ✅ Delete PDF
  const deletePDF = async (filename: string) => {
    await fetch(
      `http://localhost:8000/delete-pdf/${encodeURIComponent(filename)}`,
      { method: "DELETE" }
    );

    fetchPDFs();
  };

  return (
    <div className="flex h-screen bg-[#181a24] text-white">

      {/* ================= LEFT CHAT ================= */}
      <div className="w-3/4 flex flex-col p-6">

        <h1 className="text-2xl font-bold mb-4">
          💬 Chat with your PDFs
        </h1>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto space-y-4 pr-2">

          {messages.map((msg, i) => (
            <div
              key={i}
              className={`max-w-xl p-3 rounded-lg ${
                msg.role === "user"
                  ? "bg-blue-600 ml-auto"
                  : "bg-[#2b2f45]"
              }`}
            >
              {msg.content}
            </div>
          ))}

          {loading && (
            <div className="bg-[#2b2f45] p-3 rounded-lg w-fit animate-pulse">
              ⏳ Thinking...
            </div>
          )}

        </div>

        {/* Input */}
        <div className="flex mt-4 gap-2">
          <input
            className="flex-1 p-3 rounded bg-[#2b2f45] outline-none"
            placeholder="Ask something..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={loading}
          />
          <button
            onClick={sendMessage}
            className="bg-blue-600 px-5 rounded hover:bg-blue-700"
            disabled={loading}
          >
            Send
          </button>
        </div>

      </div>

      {/* ================= RIGHT PANEL ================= */}
      <div className="w-1/4 border-l border-gray-700 p-4 bg-[#1f2230] flex flex-col">

        {/* Upload Section */}
        <div className="bg-[#2b2f45] rounded-xl p-4 shadow-md mb-6">

          <h2 className="text-lg font-semibold mb-3">Upload PDF</h2>

          <label className="flex flex-col items-center justify-center border-2 border-dashed border-gray-500 rounded-lg p-6 cursor-pointer hover:border-blue-500 transition">

            <span className="text-3xl mb-2">⬆️</span>

            <span className="text-sm text-gray-300 mb-2">
              Drag & drop or click
            </span>

            <input
              type="file"
              accept="application/pdf"
              className="hidden"
              onChange={(e) => {
                if (e.target.files?.[0]) {
                  uploadPDF(e.target.files[0]);
                }
              }}
            />

            <span className="bg-blue-600 px-4 py-1 rounded text-sm mt-2">
              Browse Files
            </span>

            {uploading && (
              <p className="text-xs text-blue-400 mt-2 animate-pulse">
                Uploading...
              </p>
            )}

          </label>

        </div>

        {/* PDF List */}
        <div className="flex-1 overflow-y-auto">

          <h2 className="text-lg font-semibold mb-2">Your PDFs</h2>

          <p className="text-xs text-gray-400 mb-3">
            {pdfs.length} files
          </p>

          <div className="space-y-3">

            {pdfs.map((pdf, i) => (
              <div
                key={i}
                className="flex items-center justify-between bg-[#2b2f45] px-3 py-2 rounded-lg hover:bg-[#343957] transition group"
              >

                {/* Left */}
                <div className="flex items-center gap-2 overflow-hidden">
                  <span className="text-lg">📄</span>
                  <span className="truncate text-sm">{pdf}</span>
                </div>

                {/* Delete */}
                <button
                  onClick={() => deletePDF(pdf)}
                  className="opacity-0 group-hover:opacity-100 text-red-400 hover:text-red-500 transition"
                >
                  ✖
                </button>

              </div>
            ))}

          </div>

        </div>

      </div>
    </div>
  );
}