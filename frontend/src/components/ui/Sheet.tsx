import * as Dialog from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import { useRef, type ReactNode } from "react";
import { Button } from "./primitives";
import "./sheet.css";

export function Sheet({ title, description, children, onClose }: {
  title: string;
  description: string;
  children: ReactNode;
  onClose: () => void;
}) {
  const returnFocus = useRef<HTMLElement | null>(null);
  return <Dialog.Root open onOpenChange={open => { if (!open) onClose(); }}>
    <Dialog.Portal>
      <Dialog.Overlay className="ui-sheet-overlay" />
      <Dialog.Content className="ui-sheet" onCloseAutoFocus={event => {
        event.preventDefault();
        returnFocus.current?.focus();
      }} onOpenAutoFocus={() => {
        returnFocus.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
      }}>
        <header className="ui-sheet-header">
          <div><Dialog.Title>{title}</Dialog.Title><Dialog.Description>{description}</Dialog.Description></div>
          <Dialog.Close asChild><Button variant="outline" aria-label="Close case details"><X size={18} aria-hidden="true" /></Button></Dialog.Close>
        </header>
        <div className="ui-sheet-body">{children}</div>
      </Dialog.Content>
    </Dialog.Portal>
  </Dialog.Root>;
}
