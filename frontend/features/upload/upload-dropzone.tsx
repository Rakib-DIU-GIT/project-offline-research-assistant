"use client";

import { useCallback, useRef, useState } from "react";
import { FileUp } from "lucide-react";
import { useSystemStatus } from "@/hooks/use-system-status";
import { useUpload } from "@/hooks/use-upload";
import { cn } from "@/lib/utils";
import { UploadList } from "./upload-list";

export function UploadDropzone({ compact = false, className }: { compact?: boolean; className?: string }) {
  const { data: status } = useSystemStatus();
  const maxMb = status?.config.max_upload_mb ?? 50;
  const upload = useUpload(maxMb);
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const handle = useCallback(
    (list: FileList | null) => {
      if (list?.length) void upload(Array.from(list));
      if (inputRef.current) inputRef.current.value = "";
    },
    [upload],
  );

  return (
    <div className={className}>
      <div
        role="button"
        tabIndex={0}
        aria-label="Upload PDF files"
        onClick={() => inputRef.current?.click()}
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), inputRef.current?.click())}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handle(e.dataTransfer.files);
        }}
        className={cn(
          "flex cursor-pointer flex-col items-center justify-center gap-1.5 rounded-lg border border-dashed text-center transition-colors hover:border-brand/60 hover:bg-brand-soft/40",
          compact ? "px-3 py-4" : "px-4 py-8",
          dragging && "border-brand bg-brand-soft/60",
        )}
      >
        <FileUp className={cn("text-muted-foreground", compact ? "size-4" : "size-5")} />
        <p className="text-sm font-medium">{dragging ? "Drop PDFs to upload" : "Drop PDFs here or click to browse"}</p>
        <p className="text-xs text-muted-foreground">Multiple files · up to {maxMb} MB each · processed locally</p>
        <input
          ref={inputRef}
          data-testid="pdf-input"
          type="file"
          accept="application/pdf,.pdf"
          multiple
          className="sr-only"
          tabIndex={-1}
          onChange={(e) => handle(e.target.files)}
        />
      </div>
      <UploadList className="mt-2" />
    </div>
  );
}
