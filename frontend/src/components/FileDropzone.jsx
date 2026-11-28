import { useRef, useState } from "react";
import { UploadCloud } from "lucide-react";

const ACCEPTED = ".pdf,.docx,.txt";

export default function FileDropzone({ onFile, accept = ACCEPTED, label = "Upload a document", busy = false }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [name, setName] = useState("");

  function handleFiles(files) {
    const file = files?.[0];
    if (!file) return;
    setName(file.name);
    onFile(file);
  }

  return (
    <div
      onDragOver={(event) => {
        event.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault();
        setDragging(false);
        handleFiles(event.dataTransfer.files);
      }}
      className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-10 text-center transition ${
        dragging ? "border-brand-500 bg-brand-50" : "border-slate-300 bg-white"
      }`}
    >
      <UploadCloud className="mb-2 h-8 w-8 text-brand-600" aria-hidden />
      <p className="text-sm font-medium text-slate-800">{label}</p>
      <p className="mt-1 text-xs text-slate-500">PDF, DOCX or TXT · up to 10 MB</p>
      <button type="button" className="btn-secondary mt-4" disabled={busy}
        onClick={() => inputRef.current?.click()}>
        {busy ? "Uploading…" : "Choose file"}
      </button>
      {name && <p className="mt-3 text-xs text-slate-600">Selected: {name}</p>}
      <input ref={inputRef} type="file" accept={accept} className="hidden"
        onChange={(event) => handleFiles(event.target.files)} />
    </div>
  );
}
