"use client";
import { useState, type FormEvent } from "react";
import { UploadCloud } from "lucide-react";
import { errorMessage, upload } from "@/lib/api/client";
export function UploadOriginal({
  path,
  onSaved,
}: {
  path: string;
  onSaved: () => void;
}) {
  const [progress, setProgress] = useState<number | null>(null),
    [problem, setProblem] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    const original = values.get("file");
    if (
      !(original instanceof File) ||
      !original.size ||
      original.size > 25000000
    ) {
      setProblem("Choose a non-empty file up to 25 MB.");
      return;
    }
    if (!values.get("category")) values.delete("category");
    setProgress(0);
    setProblem("");
    try {
      await upload(path, values, setProgress);
      form.reset();
      onSaved();
    } catch (error) {
      setProblem(errorMessage(error));
    } finally {
      setProgress(null);
    }
  }
  return (
    <form className="upload" onSubmit={submit}>
      <label>
        Original file
        <input
          type="file"
          name="file"
          required
          accept=".pdf,.docx,.xlsx,.csv,.png,.jpg,.jpeg"
          disabled={progress !== null}
        />
      </label>
      <label>
        Category
        <select name="category" disabled={progress !== null}>
          <option value="">Uncategorised</option>
          {[
            "Invoice",
            "Purchase order",
            "Bank statement",
            "Delivery note",
            "Correspondence",
            "Other",
          ].map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      </label>
      <button className="btn" disabled={progress !== null}>
        <UploadCloud />
        {progress === null
          ? "Upload original"
          : progress === 100
            ? "Saving…"
            : progress + "%"}
      </button>
      <small className="full">
        PDF, DOCX, XLSX, CSV, PNG or JPEG · Up to 25 MB. Originals are retained
        without edits.
      </small>
      {progress !== null && (
        <progress
          className="full"
          value={progress}
          max={100}
          aria-label="Upload progress"
        />
      )}
      {problem && (
        <p className="full notice" role="alert">
          {problem} Select another file or retry.
        </p>
      )}
    </form>
  );
}
