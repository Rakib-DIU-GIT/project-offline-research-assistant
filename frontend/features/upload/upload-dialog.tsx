"use client";

import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useUiStore } from "@/stores/ui-store";
import { UploadDropzone } from "./upload-dropzone";

export function UploadDialog() {
  const open = useUiStore((s) => s.uploadDialogOpen);
  const setOpen = useUiStore((s) => s.setUploadDialogOpen);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogContent className="max-w-lg">
        <DialogHeader>
          <DialogTitle>Upload papers</DialogTitle>
          <DialogDescription>PDFs are stored and analysed on this machine only.</DialogDescription>
        </DialogHeader>
        <UploadDropzone />
      </DialogContent>
    </Dialog>
  );
}
