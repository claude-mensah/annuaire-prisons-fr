import { useState, useCallback } from 'react';
import { Check, Copy } from 'lucide-react';

interface CopyButtonProps {
  text: string;
  label?: string;
  copiedLabel?: string;
  className?: string;
  variant?: 'subtle' | 'primary' | 'icon';
  title?: string;
}

export function CopyButton({
  text,
  label = 'Copier',
  copiedLabel = 'Copié',
  className = '',
  variant = 'subtle',
  title,
}: CopyButtonProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = useCallback(async () => {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const textarea = document.createElement('textarea');
      textarea.value = text;
      textarea.style.position = 'fixed';
      textarea.style.opacity = '0';
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand('copy');
      document.body.removeChild(textarea);
    }
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1800);
  }, [text]);

  if (variant === 'icon') {
    return (
      <button
        type="button"
        onClick={handleCopy}
        title={title ?? label}
        aria-label={title ?? label}
        className={`inline-flex items-center justify-center rounded-md p-1.5 transition-colors ${
          copied
            ? 'bg-tealaccent/10 text-tealaccent'
            : 'text-slate-500 hover:bg-slate-100 hover:text-ink'
        } ${className}`}
      >
        {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
      </button>
    );
  }

  const base =
    variant === 'primary'
      ? copied
        ? 'bg-tealaccent text-white border-tealaccent'
        : 'bg-slateaccent text-white border-slateaccent hover:bg-slateaccent/90'
      : copied
        ? 'bg-tealaccent/10 text-tealaccent border-tealaccent/30'
        : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50 hover:text-ink hover:border-slate-300';

  return (
    <button
      type="button"
      onClick={handleCopy}
      title={title}
      className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors whitespace-nowrap shrink-0 ${base} ${className}`}
    >
      {copied ? (
        <>
          <Check className="h-3.5 w-3.5 shrink-0" />
          <span>{copiedLabel}</span>
        </>
      ) : (
        <>
          <Copy className="h-3.5 w-3.5 shrink-0" />
          <span>{label}</span>
        </>
      )}
    </button>
  );
}
