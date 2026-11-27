'use client';

import { Toaster } from 'react-hot-toast';

/**
 * Single app-wide toast surface, styled from the design tokens so notifications
 * do not arrive as a white rectangle on a navy page.
 */
export default function ToastProvider() {
  return (
    <Toaster
      position="bottom-right"
      gutter={12}
      toastOptions={{
        duration: 6000,
        style: {
          background: 'var(--color-surface-raised)',
          color: 'var(--color-ink)',
          border: '1px solid var(--color-edge-strong)',
          borderRadius: 'var(--radius-tile)',
          boxShadow: 'var(--shadow-card)',
          fontSize: '0.875rem',
          maxWidth: '26rem',
        },
        success: { iconTheme: { primary: 'var(--color-positive)', secondary: '#04101f' } },
        error: {
          duration: 9000,
          iconTheme: { primary: 'var(--color-critical)', secondary: '#04101f' },
        },
      }}
    />
  );
}
