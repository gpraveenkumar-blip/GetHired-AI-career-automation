import { useState } from "react";
import { Trash2 } from "lucide-react";
import { api, downloadFile } from "../services/api.js";
import { useApi } from "../hooks/useApi.js";
import { Alert, EmptyState, PageHeader, Spinner } from "../components/UI.jsx";
import FileDropzone from "../components/FileDropzone.jsx";

export default function Documents() {
  const documents = useApi(() => api.listDocuments());
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function upload(file, kind) {
    setBusy(true);
    setError("");
    try {
      const result = kind === "resume" ? await api.uploadResume(file) : await api.uploadJobDescription(file);
      await documents.refresh();
      return result;
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function remove(id) {
    if (!window.confirm("Delete this document permanently?")) return;
    try {
      await api.deleteDocument(id);
      await documents.refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <PageHeader title="Documents" description="Uploaded resumes and job descriptions, stored per account." />
      <Alert>{error}</Alert>

      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <div className="card">
          <h3 className="mb-3 font-semibold">Upload resume</h3>
          <FileDropzone label="Drop your resume here" busy={busy} onFile={(file) => upload(file, "resume")} />
        </div>
        <div className="card">
          <h3 className="mb-3 font-semibold">Upload job description</h3>
          <FileDropzone label="Drop a job description here" busy={busy}
            onFile={(file) => upload(file, "job_description")} />
        </div>
      </div>

      <div className="mt-6">
        {documents.loading ? (
          <Spinner />
        ) : !documents.data?.items?.length ? (
          <EmptyState title="No documents yet" description="Upload a resume to extract your profile." />
        ) : (
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3">File</th>
                  <th className="px-4 py-3">Kind</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Confidence</th>
                  <th className="px-4 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {documents.data.items.map((doc) => (
                  <tr key={doc.id}>
                    <td className="px-4 py-3 font-medium text-slate-800">{doc.filename}</td>
                    <td className="px-4 py-3 text-slate-600">{doc.kind.replace("_", " ")}</td>
                    <td className="px-4 py-3">
                      <span className={`badge ${doc.status === "extracted" ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}`}>
                        {doc.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-slate-600">{Math.round((doc.extraction_confidence || 0) * 100)}%</td>
                    <td className="px-4 py-3 text-right">
                      <button className="btn-secondary mr-2" onClick={() => downloadFile(`/documents/${doc.id}/download`, doc.filename)}>
                        Download
                      </button>
                      <button className="btn-danger" onClick={() => remove(doc.id)} aria-label="Delete document">
                        <Trash2 className="h-4 w-4" aria-hidden />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
