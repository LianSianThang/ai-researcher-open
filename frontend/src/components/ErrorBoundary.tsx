import { Component, type ErrorInfo, type ReactNode } from 'react';

interface State {
  error: Error | null;
}

export class ErrorBoundary extends Component<{ children: ReactNode }, State> {
  override state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  override componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error('Unhandled UI error', error, info.componentStack);
  }

  override render() {
    if (this.state.error) {
      return (
        <div className="fatal">
          <div className="fatal-card">
            <div className="page-eyebrow">Something went wrong</div>
            <h1 style={{ fontSize: 30 }}>The interface hit an unexpected error</h1>
            <p className="muted" style={{ marginTop: 10 }}>
              Your research data is safe. Reload the page to continue; if the problem persists,
              check the browser console for details.
            </p>
            <pre
              className="mono"
              style={{
                marginTop: 16,
                padding: 12,
                background: 'var(--surface-alt)',
                border: '1px solid var(--line)',
                borderRadius: 8,
                fontSize: 12,
                overflow: 'auto',
                whiteSpace: 'pre-wrap',
              }}
            >
              {this.state.error.message}
            </pre>
            <button
              type="button"
              className="btn btn-primary"
              style={{ marginTop: 18 }}
              onClick={() => window.location.reload()}
            >
              Reload
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
