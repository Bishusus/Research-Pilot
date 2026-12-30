import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import {
  ArrowLeft,
  CheckCircle2,
  Clock3,
  Compass,
  Globe2,
  HelpCircle,
  Info,
  Plus,
  Route,
  Sparkles,
  Users,
} from 'lucide-react';
import { PlanDecisionCard } from '@/components/research/PlanDecisionCard';
import { QuestionEditorCard } from '@/components/research/QuestionEditorCard';
import { StepIndicator } from '@/components/research/StepIndicator';
import { EmptyState } from '@/components/common/States';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { useResearch } from '@/context/ResearchContext';
import { useToast } from '@/context/ToastContext';
import { DEPTH_LABELS, REPORT_TYPE_LABELS } from '@/lib/constants';
import { uid } from '@/lib/utils';
import { USE_MOCKS } from '@/services/apiClient';
import type { ResearchQuestion } from '@/types';

export default function PlanningPage() {
  const navigate = useNavigate();
  const { draft, startResearch, approvePlan } = useResearch();
  const { toast } = useToast();
  const plan = draft?.plan;

  const [questions, setQuestions] = useState<ResearchQuestion[]>(() => plan?.questions ?? []);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingText, setEditingText] = useState('');
  const [approving, setApproving] = useState(false);

  if (!draft || !plan) {
    return (
      <div className="page-shell">
        <EmptyState
          icon={HelpCircle}
          title="No research plan to review"
          description="Start by configuring a research brief. ResearchPilot will then generate a plan you can edit here."
          action={
            <Button onClick={() => navigate('/research/new')}>
              <ArrowLeft className="h-4 w-4" />
              Configure research brief
            </Button>
          }
        />
      </div>
    );
  }

  const handleStartEdit = (question: ResearchQuestion) => {
    if (editingId && editingId !== question.id) {
      toast({
        title: 'Finish your current edit first',
        description: 'Save or cancel the open question before editing another one.',
        variant: 'warning',
      });
      return;
    }
    setEditingId(question.id);
    setEditingText(question.text);
  };

  const handleSave = () => {
    if (!editingId) return;
    const trimmed = editingText.trim();
    if (!trimmed) {
      toast({ title: 'Question cannot be empty', description: 'Write a question or cancel to discard it.', variant: 'warning' });
      return;
    }
    setQuestions((current) => current.map((question) => (question.id === editingId ? { ...question, text: trimmed } : question)));
    setEditingId(null);
    setEditingText('');
  };

  const handleCancel = () => {
    if (!editingId) return;
    const currentQuestion = questions.find((question) => question.id === editingId);
    if (currentQuestion && !currentQuestion.text.trim()) {
      setQuestions((current) => current.filter((question) => question.id !== editingId));
    }
    setEditingId(null);
    setEditingText('');
  };

  const handleDelete = (questionId: string) => {
    setQuestions((current) => current.filter((question) => question.id !== questionId));
    if (editingId === questionId) {
      setEditingId(null);
      setEditingText('');
    }
    toast({ title: 'Question removed', description: 'You can add a new question at any time.' });
  };

  const handleMove = (index: number, direction: -1 | 1) => {
    const target = index + direction;
    if (target < 0 || target >= questions.length) return;
    setQuestions((current) => {
      const next = [...current];
      [next[index], next[target]] = [next[target], next[index]];
      return next;
    });
  };

  const handleAdd = () => {
    if (editingId) {
      toast({
        title: 'Finish your current edit first',
        description: 'Save or cancel the open question before adding another.',
        variant: 'warning',
      });
      return;
    }
    const id = uid('q');
    setQuestions((current) => [
      ...current,
      {
        id,
        text: '',
        rationale: 'Added by you to sharpen the scope of this research.',
        status: 'pending',
      },
    ]);
    setEditingId(id);
    setEditingText('');
    window.setTimeout(() => {
      document.getElementById(`question-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }, 80);
  };

  const handleApprove = async () => {
    if (approving) return;
    if (editingId) {
      toast({ title: 'Save or cancel your edit first', variant: 'warning' });
      return;
    }
    if (questions.length === 0) {
      toast({ title: 'Add at least one research question', variant: 'warning' });
      return;
    }
    const cleaned = questions
      .map((question) => ({ ...question, text: question.text.trim() }))
      .filter((question) => question.text.length > 0);
    if (cleaned.length === 0) {
      toast({ title: 'Add at least one research question', variant: 'warning' });
      return;
    }
    if (USE_MOCKS) {
      const updatedPlan = { ...plan, questions: cleaned };
      const project = startResearch(updatedPlan, draft.config);
      toast({
        title: 'Research started',
        description: 'ResearchPilot is now searching sources and collecting evidence.',
        variant: 'success',
      });
      navigate(`/research/${project.id}/live`);
      return;
    }
    if (!draft.projectId) {
      toast({
        title: 'This plan is no longer linked to a project',
        description: 'Configure the research brief again to generate a fresh plan.',
        variant: 'error',
      });
      return;
    }
    setApproving(true);
    try {
      await approvePlan(draft.projectId, cleaned);
      toast({
        title: 'Research started',
        description: 'ResearchPilot is now searching sources and collecting evidence.',
        variant: 'success',
      });
      navigate(`/research/${draft.projectId}/live`);
    } catch (error) {
      toast({
        title: 'Could not start the research',
        description: error instanceof Error ? error.message : 'Please try again.',
        variant: 'error',
      });
      setApproving(false);
    }
  };

  const parsedMethodology = plan.methodology.map((step) => {
    const [title, ...rest] = step.split(' — ');
    return { title, detail: rest.join(' — ') };
  });

  return (
    <div className="relative">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-[300px] bg-radial-fade" />
      <div className="page-shell relative">
        <motion.header
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.32 }}
          className="mb-6"
        >
          <Button variant="ghost" size="sm" className="-ml-2.5 mb-3 text-muted-foreground" onClick={() => navigate('/research/new')}>
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to configuration
          </Button>
          <div className="flex flex-col gap-4 xl:flex-row xl:items-end xl:justify-between">
            <div className="max-w-2xl">
              <div className="mb-2.5 flex flex-wrap items-center gap-3">
                <p className="label-caps text-primary">New research</p>
                <StepIndicator current={2} />
              </div>
              <h1 className="text-[26px] font-semibold leading-tight tracking-[-0.035em] text-foreground sm:text-[30px]">
                Your Research Plan
              </h1>
              <p className="mt-2 text-[14.5px] leading-relaxed text-muted-foreground">
                ResearchPilot interpreted your brief and drafted a plan. Review every part, refine the questions, then
                approve the plan to begin.
              </p>
            </div>
            <Badge variant="accent" className="w-fit px-3 py-1">
              <Sparkles className="h-3.5 w-3.5" />
              AI-generated plan
            </Badge>
          </div>
        </motion.header>

        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_330px]">
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: 0.05 }}
            className="min-w-0 space-y-5"
          >
            {/* Brief interpretation */}
            <section className="surface-card relative overflow-hidden" aria-labelledby="interpretation-heading">
              <div className="relative p-5 sm:p-6">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
                      <Sparkles className="h-4 w-4" strokeWidth={1.9} />
                    </span>
                    <div>
                      <h2 id="interpretation-heading" className="text-[15px] font-semibold tracking-[-0.015em] text-foreground">
                        How we interpreted your brief
                      </h2>
                      <p className="text-[12px] text-muted-foreground">A short restatement of what this research should achieve.</p>
                    </div>
                  </div>
                  <Badge variant="success" className="hidden shrink-0 sm:inline-flex">
                    <CheckCircle2 className="h-3 w-3" />
                    Interpreted
                  </Badge>
                </div>

                <div className="mt-5 rounded-xl border border-border bg-secondary/30 p-4">
                  <p className="label-caps">Original research objective</p>
                  <p className="mt-2 text-[14px] leading-relaxed text-foreground/90">“{plan.config.objectives}”</p>
                </div>

                <div className="mt-4">
                  <p className="label-caps">Objective summary</p>
                  <p className="mt-2 text-[14.5px] leading-[1.7] tracking-[-0.005em] text-foreground/90">{plan.objectiveSummary}</p>
                </div>

                <div className="mt-5 flex flex-wrap gap-2 border-t border-border/70 pt-4">
                  <Badge variant="secondary">{DEPTH_LABELS[plan.config.depth]}</Badge>
                  <Badge variant="secondary">{REPORT_TYPE_LABELS[plan.config.reportType]} report</Badge>
                  <Badge variant="secondary">
                    <Users className="h-3 w-3" />
                    {plan.config.targetAudience}
                  </Badge>
                  <Badge variant="secondary">
                    <Globe2 className="h-3 w-3" />
                    Up to {plan.estimatedSources} sources
                  </Badge>
                  <Badge variant="secondary">
                    <Clock3 className="h-3 w-3" />
                    {plan.estimatedDuration}
                  </Badge>
                </div>
              </div>
            </section>

            {/* Questions */}
            <section className="surface-card p-5 sm:p-6" aria-labelledby="questions-heading">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
                    <HelpCircle className="h-4 w-4" strokeWidth={1.9} />
                  </span>
                  <div>
                    <h2 id="questions-heading" className="flex items-center gap-2 text-[15px] font-semibold tracking-[-0.015em] text-foreground">
                      Research questions
                      <span className="rounded-full border border-border bg-secondary/60 px-2 py-0.5 text-[10.5px] font-semibold tabular-nums text-muted-foreground">
                        {questions.length}
                      </span>
                    </h2>
                    <p className="text-[12px] text-muted-foreground">
                      These questions define the scope. Edit the wording, reorder them, or add your own.
                    </p>
                  </div>
                </div>
                <Button variant="outline" size="sm" onClick={handleAdd} disabled={editingId !== null}>
                  <Plus className="h-3.5 w-3.5" />
                  Add question
                </Button>
              </div>

              <div className="mt-5">
                {questions.length === 0 ? (
                  <EmptyState
                    icon={HelpCircle}
                    title="No research questions yet"
                    description="Add a question to define what this research should answer. Clear, specific questions lead to better reports."
                    action={
                      <Button variant="outline" size="sm" onClick={handleAdd}>
                        <Plus className="h-3.5 w-3.5" />
                        Add your first question
                      </Button>
                    }
                    className="py-10"
                  />
                ) : (
                  <motion.ul layout className="space-y-2.5">
                    <AnimatePresence initial={false}>
                      {questions.map((question, index) => (
                        <QuestionEditorCard
                          key={question.id}
                          question={question}
                          index={index}
                          total={questions.length}
                          editing={editingId === question.id}
                          editingText={editingText}
                          actionsDisabled={editingId !== null && editingId !== question.id}
                          onEditingTextChange={setEditingText}
                          onStartEdit={() => handleStartEdit(question)}
                          onSave={handleSave}
                          onCancel={handleCancel}
                          onDelete={() => handleDelete(question.id)}
                          onMoveUp={() => handleMove(index, -1)}
                          onMoveDown={() => handleMove(index, 1)}
                        />
                      ))}
                    </AnimatePresence>
                  </motion.ul>
                )}
              </div>

              <p className="mt-4 flex items-start gap-1.5 text-[11.5px] leading-relaxed text-muted-foreground">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                Aim for 3–6 questions. Each one should be answerable with public evidence and should connect to your objective.
              </p>
            </section>

            {/* Methodology + areas */}
            <div className="grid gap-5 md:grid-cols-2">
              <section className="surface-card p-5 sm:p-6" aria-labelledby="methodology-heading">
                <div className="flex items-center gap-2.5">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-secondary text-muted-foreground">
                    <Route className="h-4 w-4" strokeWidth={1.9} />
                  </span>
                  <div>
                    <h2 id="methodology-heading" className="text-[15px] font-semibold tracking-[-0.015em] text-foreground">
                      Research methodology
                    </h2>
                    <p className="text-[12px] text-muted-foreground">How the research will be conducted.</p>
                  </div>
                </div>

                <ol className="mt-5 space-y-4">
                  {parsedMethodology.map((step, index) => (
                    <li key={`${step.title}-${index}`} className="flex gap-3">
                      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-border bg-background text-[11px] font-semibold tabular-nums text-muted-foreground">
                        {index + 1}
                      </span>
                      <div className="min-w-0 pt-0.5">
                        <p className="text-[13px] font-semibold leading-snug text-foreground">{step.title}</p>
                        {step.detail && <p className="mt-1 text-[12px] leading-relaxed text-muted-foreground">{step.detail}</p>}
                      </div>
                    </li>
                  ))}
                </ol>
              </section>

              <section className="surface-card p-5 sm:p-6" aria-labelledby="areas-heading">
                <div className="flex items-center gap-2.5">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-secondary text-muted-foreground">
                    <Compass className="h-4 w-4" strokeWidth={1.9} />
                  </span>
                  <div>
                    <h2 id="areas-heading" className="text-[15px] font-semibold tracking-[-0.015em] text-foreground">
                      Suggested research areas
                    </h2>
                    <p className="text-[12px] text-muted-foreground">Themes that will structure discovery.</p>
                  </div>
                </div>

                <div className="mt-5 space-y-2.5">
                  {plan.researchAreas.map((area, index) => (
                    <div
                      key={area.title}
                      className="rounded-xl border border-border bg-background/40 p-3.5 transition-colors hover:bg-secondary/30"
                    >
                      <div className="flex items-center gap-2">
                        <span className="text-[11px] font-semibold tabular-nums text-primary/80">0{index + 1}</span>
                        <p className="text-[13px] font-semibold text-foreground">{area.title}</p>
                      </div>
                      <p className="mt-1.5 text-[12px] leading-relaxed text-muted-foreground">{area.description}</p>
                    </div>
                  ))}
                </div>
              </section>
            </div>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: 0.1 }}
            className="hidden lg:block"
          >
            <PlanDecisionCard
              questionsCount={questions.length}
              estimatedSources={plan.estimatedSources}
              estimatedDuration={plan.estimatedDuration}
              reportTypeLabel={`${REPORT_TYPE_LABELS[plan.config.reportType]} report`}
              audience={plan.config.targetAudience}
              editing={editingId !== null}
              approving={approving}
              onApprove={() => { void handleApprove(); }}
              onBack={() => navigate('/research/new')}
            />
          </motion.div>
        </div>

        <div className="mt-5 lg:hidden">
          <PlanDecisionCard
            questionsCount={questions.length}
            estimatedSources={plan.estimatedSources}
            estimatedDuration={plan.estimatedDuration}
            reportTypeLabel={`${REPORT_TYPE_LABELS[plan.config.reportType]} report`}
            audience={plan.config.targetAudience}
            editing={editingId !== null}
            approving={approving}
            onApprove={() => { void handleApprove(); }}
            onBack={() => navigate('/research/new')}
          />
        </div>
      </div>
    </div>
  );
}
