interface SpinnerProps {
  readonly className?: string;
  readonly label?: string;
}

/** Indeterminate progress indicator. Decorative unless given a `label`. */
export default function Spinner({ className = 'h-4 w-4', label }: SpinnerProps) {
  return (
    <span
      className={`inline-block shrink-0 animate-spin rounded-full border-2 border-current border-t-transparent ${className}`}
      role={label === undefined ? 'presentation' : 'status'}
      aria-label={label}
      aria-hidden={label === undefined}
    />
  );
}
