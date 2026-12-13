import {
  createContext,
  useContext,
  useEffect,
  useId,
  useRef,
  type ButtonHTMLAttributes,
  type ReactNode,
} from 'react';
import { createPortal } from 'react-dom';
import { AlertIcon, InfoIcon, XIcon } from './icons';

/* --------------------------------------------------------------------------
   Button
   -------------------------------------------------------------------------- */

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'danger-ghost';
type Size = 'sm' | 'md' | 'lg';

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  block?: boolean;
  loading?: boolean;
  icon?: ReactNode;
}

export function Button({
  variant = 'secondary',
  size = 'md',
  block = false,
  loading = false,
  icon,
  className = '',
  children,
  disabled,
  type = 'button',
  ...props
}: ButtonProps) {
  const classes = [
    'btn',
    `btn-${variant}`,
    size !== 'md' ? `btn-${size}` : '',
    block ? 'btn-block' : '',
    className,
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <button
      type={type}
      className={classes}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...props}
    >
      {loading ? <span className="spinner spinner-light" aria-hidden /> : icon}
      {children}
    </button>
  );
}

export function IconButton({
  label,
  children,
  variant = 'ghost',
  className = '',
  type = 'button',
  ...props
}: Omit<ButtonProps, 'children' | 'icon'> & { label: string; children: ReactNode }) {
  return (
    <button
      type={type}
      className={`btn btn-${variant} btn-icon ${className}`.trim()}
      aria-label={label}
      title={label}
      {...props}
    >
      {children}
    </button>
  );
}

/* --------------------------------------------------------------------------
   Field & inputs
   -------------------------------------------------------------------------- */

export interface FieldProps {
  label?: ReactNode;
  hint?: ReactNode;
  error?: string | null;
  optional?: boolean;
  htmlFor?: string;
  children: ReactNode;
  className?: string;
}

export function Field({ label, hint, error, optional, htmlFor, children, className }: FieldProps) {
  return (
    <div className={`field ${error ? 'field-error' : ''} ${className ?? ''}`.trim()}>
      {label ? (
        <label className="label" htmlFor={htmlFor}>
          {label}
          {optional ? <span className="label-optional">(optional)</span> : null}
        </label>
      ) : null}
      {children}
      {error ? <p className="error-text">{error}</p> : hint ? <p className="hint">{hint}</p> : null}
    </div>
  );
}

export function useFieldId(prefix = 'field'): string {
  const id = useId();
  return `${prefix}-${id.replace(/:/g, '')}`;
}

/* --------------------------------------------------------------------------
   Badges & status
   -------------------------------------------------------------------------- */

export type BadgeTone = 'neutral' | 'primary' | 'success' | 'warning' | 'danger' | 'outline';

export function Badge({
  children,
  tone = 'neutral',
  dot = false,
}: {
  children: ReactNode;
  tone?: BadgeTone;
  dot?: boolean;
}) {
  return (
    <span className={`badge ${tone === 'neutral' ? '' : `badge-${tone}`}`.trim()}>
      {dot ? <span className="dot" aria-hidden /> : null}
      {children}
    </span>
  );
}

const STATUS_TONES: Record<string, BadgeTone> = {
  queued: 'neutral',
  running: 'primary',
  completed: 'success',
  failed: 'danger',
  active: 'success',
  archived: 'outline',
  suspended: 'danger',
};

const STATUS_LABELS: Record<string, string> = {
  queued: 'Queued',
  running: 'Running',
  completed: 'Completed',
  failed: 'Failed',
  active: 'Active',
  archived: 'Archived',
  suspended: 'Suspended',
};

export function StatusBadge({ status }: { status: string }) {
  return (
    <Badge tone={STATUS_TONES[status] ?? 'neutral'} dot>
      {STATUS_LABELS[status] ?? status}
    </Badge>
  );
}

/* --------------------------------------------------------------------------
   Loading / empty
   -------------------------------------------------------------------------- */

export function Spinner({ light = false }: { light?: boolean }) {
  return <span className={`spinner ${light ? 'spinner-light' : ''}`.trim()} aria-hidden />;
}

export function LoadingPanel({ label = 'Loading…', height = 220 }: { label?: string; height?: number }) {
  return (
    <div
      className="empty"
      style={{ minHeight: height }}
      role="status"
      aria-live="polite"
    >
      <Spinner />
      <p className="small muted">{label}</p>
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon?: ReactNode;
  title: string;
  description?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="empty">
      {icon ? <div className="empty-icon">{icon}</div> : null}
      <h3>{title}</h3>
      {description ? <p>{description}</p> : null}
      {action ? <div style={{ marginTop: 6 }}>{action}</div> : null}
    </div>
  );
}

/* --------------------------------------------------------------------------
   Callout
   -------------------------------------------------------------------------- */

export function Callout({
  tone = 'info',
  title,
  children,
  action,
}: {
  tone?: 'info' | 'warning' | 'danger' | 'success' | 'neutral';
  title?: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  const Icon = tone === 'warning' || tone === 'danger' ? AlertIcon : InfoIcon;
  return (
    <div className={`callout ${tone === 'neutral' ? '' : `callout-${tone}`}`.trim()} role="note">
      <Icon size={17} className="callout-icon" />
      <div style={{ flex: 1 }}>
        {title ? <strong style={{ display: 'block', marginBottom: 2 }}>{title}</strong> : null}
        <div>{children}</div>
      </div>
      {action}
    </div>
  );
}

/* --------------------------------------------------------------------------
   Tabs
   -------------------------------------------------------------------------- */

export interface TabItem<T extends string> {
  id: T;
  label: string;
  icon?: ReactNode;
  count?: number;
}

export function Tabs<T extends string>({
  items,
  value,
  onChange,
  label,
}: {
  items: Array<TabItem<T>>;
  value: T;
  onChange: (value: T) => void;
  label: string;
}) {
  return (
    <div className="tabs" role="tablist" aria-label={label}>
      {items.map((item) => (
        <button
          key={item.id}
          type="button"
          role="tab"
          className="tab"
          aria-selected={value === item.id}
          tabIndex={value === item.id ? 0 : -1}
          onClick={() => onChange(item.id)}
        >
          {item.icon}
          {item.label}
          {typeof item.count === 'number' ? <span className="tab-count">{item.count}</span> : null}
        </button>
      ))}
    </div>
  );
}

/* --------------------------------------------------------------------------
   Dialog
   -------------------------------------------------------------------------- */

export function Dialog({
  open,
  onClose,
  title,
  description,
  children,
  footer,
  wide = false,
  labelledBy,
}: {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  description?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  wide?: boolean;
  labelledBy?: string;
}) {
  const closeRef = useRef<HTMLButtonElement>(null);
  const titleId = useFieldId('dialog-title');
  const descId = useFieldId('dialog-desc');

  useEffect(() => {
    if (!open) return;
    const previous = document.activeElement as HTMLElement | null;
    const { overflow } = document.body.style;
    document.body.style.overflow = 'hidden';
    closeRef.current?.focus();

    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.stopPropagation();
        onClose();
      }
    };
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('keydown', onKey);
      document.body.style.overflow = overflow;
      previous?.focus?.();
    };
  }, [open, onClose]);

  if (!open) return null;

  return createPortal(
    <div
      className="dialog-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        className={`dialog ${wide ? 'dialog-wide' : ''}`.trim()}
        role="dialog"
        aria-modal="true"
        aria-labelledby={labelledBy ?? titleId}
        aria-describedby={description ? descId : undefined}
      >
        <div className="dialog-header">
          <div>
            <h2 id={labelledBy ?? titleId} style={{ fontSize: 22 }}>
              {title}
            </h2>
            {description ? (
              <p id={descId} className="panel-subtitle">
                {description}
              </p>
            ) : null}
          </div>
          <button
            ref={closeRef}
            type="button"
            className="btn btn-ghost btn-icon"
            aria-label="Close dialog"
            onClick={onClose}
          >
            <XIcon size={18} />
          </button>
        </div>
        <div className="dialog-body">{children}</div>
        {footer ? <div className="dialog-footer">{footer}</div> : null}
      </div>
    </div>,
    document.body,
  );
}

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = 'Confirm',
  destructive = false,
  busy = false,
  onCancel,
  onConfirm,
}: {
  open: boolean;
  title: string;
  description: ReactNode;
  confirmLabel?: string;
  destructive?: boolean;
  busy?: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  return (
    <Dialog
      open={open}
      onClose={onCancel}
      title={title}
      footer={
        <>
          <Button onClick={onCancel} disabled={busy}>
            Cancel
          </Button>
          <Button
            variant={destructive ? 'danger' : 'primary'}
            onClick={onConfirm}
            loading={busy}
          >
            {confirmLabel}
          </Button>
        </>
      }
    >
      <div style={{ color: 'var(--ink-soft)', fontSize: 14.5 }}>{description}</div>
    </Dialog>
  );
}

/* --------------------------------------------------------------------------
   Theme context is intentionally absent: the editorial light theme is the
   single source of truth for both products. The provider below only exists so
   feature-level UI can later switch density without prop drilling.
   -------------------------------------------------------------------------- */

type UiContextValue = { compactTables: boolean };
const UiContext = createContext<UiContextValue>({ compactTables: false });

export function UiProvider({ children }: { children: ReactNode }) {
  return <UiContext.Provider value={{ compactTables: false }}>{children}</UiContext.Provider>;
}

export function useUi(): UiContextValue {
  return useContext(UiContext);
}
