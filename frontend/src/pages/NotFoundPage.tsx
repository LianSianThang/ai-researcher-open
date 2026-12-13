import { Link } from 'react-router-dom';
import { Button, EmptyState } from '../components/ui';
import { SearchIcon } from '../components/icons';

export function NotFoundPage() {
  return (
    <div className="panel">
      <EmptyState
        icon={<SearchIcon size={22} />}
        title="That page does not exist"
        description="The link may be stale, or the project may have been deleted."
        action={
          <Link to="/" className="btn btn-primary btn-sm">
            Back to projects
          </Link>
        }
      />
      <div style={{ padding: '0 22px 22px', textAlign: 'center' }}>
        <Button
          size="sm"
          variant="ghost"
          onClick={() => {
            window.location.reload();
          }}
        >
          Reload the app
        </Button>
      </div>
    </div>
  );
}
