import { Link } from 'react-router-dom';
import { ArrowLeft, Compass } from 'lucide-react';
import { EmptyState } from '@/components/common/States';
import { Button } from '@/components/ui/button';

export default function NotFoundPage() {
  return (
    <div className="page-shell">
      <EmptyState
        icon={Compass}
        title="Page not found"
        description="The page you are looking for does not exist, or it may have moved. Head back to your workspace to continue."
        action={
          <Button asChild>
            <Link to="/">
              <ArrowLeft className="h-4 w-4" />
              Back to dashboard
            </Link>
          </Button>
        }
        className="mt-10"
      />
    </div>
  );
}
