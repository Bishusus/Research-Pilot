import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { CalendarDays, Plus } from 'lucide-react';
import { RecentResearch } from '@/components/dashboard/RecentResearch';
import { ResearchPromptCard } from '@/components/dashboard/ResearchPromptCard';
import { Button } from '@/components/ui/button';
import { useResearch } from '@/context/ResearchContext';
import { USE_MOCKS } from '@/services/apiClient';

export default function DashboardPage() {
  const navigate = useNavigate();
  const { beginDraft } = useResearch();
  const today = new Intl.DateTimeFormat('en-US', {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
  }).format(new Date());

  return (
    <div className="relative">
      <div className="page-shell relative">
        <motion.header
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
          className="mb-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between"
        >
          <div>
            <p className="mb-2.5 inline-flex items-center gap-1.5 text-[11.5px] font-medium text-muted-foreground">
              <CalendarDays className="h-3.5 w-3.5" />
              {today}
            </p>
            <h1 className="text-[28px] font-semibold leading-tight tracking-[-0.035em] text-foreground sm:text-[32px]">
              Good morning.
            </h1>
            <p className="mt-1.5 text-[15px] text-muted-foreground">What would you like to research today?</p>
          </div>
          <Button
            variant="outline"
            size="default"
            onClick={() => {
              beginDraft();
              navigate('/research/new');
            }}
            className="w-fit"
          >
            <Plus className="h-4 w-4" />
            New Research
          </Button>
        </motion.header>

        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.04, ease: [0.22, 1, 0.36, 1] }}
        >
          <ResearchPromptCard />
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.18, ease: [0.22, 1, 0.36, 1] }}
          className="mt-7"
        >
          <RecentResearch />
        </motion.div>

        <footer className="mt-10 flex flex-wrap items-center justify-between gap-2 border-t border-border/70 pb-2 pt-5 text-[11.5px] text-muted-foreground">
          <span>
            {USE_MOCKS
              ? 'ResearchPilot workspace · All research is saved locally in this demo.'
              : 'ResearchPilot workspace · Research and reports are stored by the backend.'}
          </span>
          <Link to="/analytics" className="font-medium transition-colors hover:text-foreground">
            View research analytics →
          </Link>
        </footer>
      </div>
    </div>
  );
}
