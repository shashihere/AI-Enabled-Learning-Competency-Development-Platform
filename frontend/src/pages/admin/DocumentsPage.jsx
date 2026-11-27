import { useEffect, useState } from "react";
import { FileText, Sparkles, Upload } from "lucide-react";
import api from "../../services/api";

export default function DocumentsPage() {
  const [docs, setDocs] = useState([]);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [extractingId, setExtractingId] = useState(null);
  const [error, setError] = useState("");

  const loadDocs = () => {
    api.get("documents/").then((res) => setDocs(res.data || []));
  };

  useEffect(() => {
    loadDocs();
  }, []);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) return;
    setError("");
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      if (title) formData.append("title", title);
      if (description) formData.append("description", description);
      await api.post("documents/upload/", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setTitle("");
      setDescription("");
      setFile(null);
      loadDocs();
    } catch (err) {
      setError(err.response?.data?.detail || "Upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleExtractTopics = async (docId) => {
    setExtractingId(docId);
    try {
      await api.post("ai/extract-topics/", { document_id: docId });
      loadDocs();
    } finally {
      setExtractingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-xl p-6">
        <h1 className="text-xl font-bold text-[#0f2942]">Learning Materials &amp; RAG Indexing</h1>
        <p className="text-sm text-slate-600 mt-1 mb-5">
          Upload PDF, DOCX, or TXT training manuals. Text is automatically extracted, chunked, and indexed for Hugging Face AI question generation.
        </p>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
            {error}
          </div>
        )}

        <form onSubmit={handleUpload} className="grid grid-cols-1 md:grid-cols-3 gap-3 items-end">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Material Title</label>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. CPI Compilation Handbook"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">PDF / DOCX / TXT File</label>
            <input
              type="file"
              accept=".pdf,.docx,.txt"
              required
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="w-full text-sm text-slate-600 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-slate-100 file:text-[#0f2942] file:font-semibold"
            />
          </div>
          <button
            type="submit"
            disabled={uploading}
            className="px-4 py-2 rounded-lg bg-[#0f2942] hover:bg-[#183b5c] text-white text-sm font-semibold inline-flex items-center justify-center gap-2"
          >
            <Upload size={16} />
            {uploading ? "Processing..." : "Upload & Index"}
          </button>
        </form>
      </div>

      <div className="space-y-4">
        {docs.map((doc) => (
          <div key={doc.id} className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
              <div className="flex items-start gap-3">
                <FileText size={22} className="text-[#0f2942] mt-0.5 shrink-0" />
                <div>
                  <h3 className="font-bold text-slate-900">{doc.title}</h3>
                  <div className="text-xs text-slate-500">
                    {doc.file_type.toUpperCase()} &middot; {doc.page_count} pages &middot; {doc.chunk_count} RAG chunks &middot;{" "}
                    <span className="font-semibold text-emerald-700 capitalize">{doc.processing_status}</span>
                  </div>
                </div>
              </div>
              <button
                onClick={() => handleExtractTopics(doc.id)}
                disabled={extractingId === doc.id}
                className="px-3.5 py-1.5 rounded-lg border border-emerald-700 text-emerald-700 hover:bg-emerald-50 text-xs font-semibold inline-flex items-center gap-1.5 self-start"
              >
                <Sparkles size={14} />
                {extractingId === doc.id ? "Extracting..." : "Extract AI Topics"}
              </button>
            </div>

            {doc.topics?.length > 0 && (
              <div className="pt-3 border-t border-slate-100 grid grid-cols-1 md:grid-cols-2 gap-2.5">
                {doc.topics.map((t) => (
                  <div key={t.id} className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                    <div className="font-semibold text-xs text-[#0f2942]">{t.title}</div>
                    <div className="text-xs text-slate-600 mt-1">{t.summary}</div>
                    {t.suggested_competency_name && (
                      <div className="text-[11px] text-emerald-700 font-semibold mt-1">
                        Suggested Competency: {t.suggested_competency_name}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
