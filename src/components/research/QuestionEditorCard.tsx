import { motion } from 'framer-motion';
import { Check, ChevronDown, ChevronUp, Lightbulb, Pencil, Trash2, X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { cn } from '@/lib/utils';
import type { ResearchQuestion } from '@/types';

interface QuestionEditorCardProps {
  question: ResearchQuestion;
  index: number;
  total: number;
  editing: boolean;
  editingText: string;
  actionsDisabled?: boolean;
  onEditingTextChange: (value: string) => void;
  onStartEdit: () => void;
  onSave: () => void;
  onCancel: () => void;
  onDelete: () => void;
  onMoveUp: () => void;
  onMoveDown: () => void;
}

export function QuestionEditorCard({
  question,
  index,
  total,
  editing,
  editingText,
  actionsDisabled = false,
  onEditingTextChange,
  onStartEdit,
  onSave,
  onCancel,
  onDelete,
  onMoveUp,
  onMoveDown,
}: QuestionEditorCardProps) {
  return (
    <motion.li
      layout
      id={`question-${question.id}`}
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, height: 0, marginTop: 0, paddingTop: 0, paddingBottom: 0 }}
      transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
      className={cn(
        'group rounded-xl border bg-card transition-all duration-150',
        editing
          ? 'border-primary/45 p-4 shadow-[0_0_0_2px_hsl(var(--primary)/0.08)] sm:p-5'
          : 'border-border p-4 hover:border-border hover:shadow-soft sm:px-5 sm:py-4',
      )}
    >
      {editing ? (
        <div className="flex items-start gap-3.5">
          <span className="mt-5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-accent text-[11.5px] font-semibold tabular-nums text-accent-foreground">
            {String(index + 1).padStart(2, '0')}
          </span>
          <div className="min-w-0 flex-1">
            <div className="mb-2 flex items-center justify-between gap-2">
              <Label htmlFor={`edit-${question.id}`} className="text-[12.5px]">
                Research question {index + 1}
              </Label>
              <span className="text-[11px] tabular-nums text-muted-foreground">{editingText.length}/240</span>
            </div>
            <Textarea
              id={`edit-${question.id}`}
              autoFocus
              value={editingText}
              maxLength={240}
              rows={3}
              onChange={(event) => onEditingTextChange(event.target.value)}
              onKeyDown={(event) => {
                if ((event.metaKey || event.ctrlKey) && event.key === 'Enter') {
                  event.preventDefault();
                  onSave();
                }
                if (event.key === 'Escape') {
                  event.preventDefault();
                  onCancel();
                }
              }}
              placeholder="Write a clear, answerable research question…"
              className="min-h-[88px] text-[14px]"
            />
            <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
              <p className="text-[11.5px] text-muted-foreground">
                Press <kbd className="rounded border border-border bg-secondary/60 px-1 text-[10px]">⌘ / Ctrl + ↵</kbd> to save.
              </p>
              <div className="flex items-center gap-1.5">
                <Button variant="ghost" size="sm" onClick={onCancel}>
                  <X className="h-3.5 w-3.5" />
                  Cancel
                </Button>
                <Button size="sm" onClick={onSave} disabled={!editingText.trim()}>
                  <Check className="h-3.5 w-3.5" />
                  Save question
                </Button>
              </div>
            </div>
          </div>
        </div>
      ) : (
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:gap-3.5">
          <div className="flex min-w-0 flex-1 items-start gap-3.5">
            <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-secondary text-[11.5px] font-semibold tabular-nums text-muted-foreground transition-colors group-hover:bg-accent group-hover:text-accent-foreground">
              {String(index + 1).padStart(2, '0')}
            </span>
            <div className="min-w-0 flex-1">
              <p className="text-[14px] font-medium leading-relaxed tracking-[-0.005em] text-foreground">{question.text}</p>
              {question.rationale && (
                <p className="mt-2 flex items-start gap-1.5 text-[12px] leading-relaxed text-muted-foreground">
                  <Lightbulb className="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted-foreground/65" strokeWidth={1.8} />
                  <span>{question.rationale}</span>
                </p>
              )}
            </div>
          </div>

          <div className="flex shrink-0 items-center justify-end gap-0.5 self-end sm:self-start">
            <Button
              variant="ghost"
              size="icon-sm"
              onClick={onMoveUp}
              disabled={index === 0 || actionsDisabled}
              title="Move question up"
              aria-label={`Move question ${index + 1} up`}
              className="text-muted-foreground"
            >
              <ChevronUp className="h-4 w-4" />
            </Button>
            <Button
              variant="ghost"
              size="icon-sm"
              onClick={onMoveDown}
              disabled={index === total - 1 || actionsDisabled}
              title="Move question down"
              aria-label={`Move question ${index + 1} down`}
              className="text-muted-foreground"
            >
              <ChevronDown className="h-4 w-4" />
            </Button>
            <span className="mx-1 h-4 w-px bg-border" aria-hidden="true" />
            <Button
              variant="ghost"
              size="icon-sm"
              onClick={onStartEdit}
              disabled={actionsDisabled}
              title="Edit question"
              aria-label={`Edit question ${index + 1}`}
              className="text-muted-foreground"
            >
              <Pencil className="h-3.5 w-3.5" />
            </Button>
            <Button
              variant="ghost"
              size="icon-sm"
              onClick={onDelete}
              disabled={actionsDisabled}
              title="Delete question"
              aria-label={`Delete question ${index + 1}`}
              className="text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>
      )}
    </motion.li>
  );
}
