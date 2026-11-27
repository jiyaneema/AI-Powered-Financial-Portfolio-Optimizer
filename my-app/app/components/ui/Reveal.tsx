'use client';

import { motion, useReducedMotion } from 'framer-motion';
import type { ReactNode } from 'react';

interface RevealProps {
  readonly children: ReactNode;
  readonly className?: string;
  /** Stagger index — each step adds 60ms, capped by the caller's list length. */
  readonly index?: number;
}

/**
 * Entrance transition for cards and chart panels.
 *
 * When `prefers-reduced-motion` is set the element renders statically, with no
 * animated wrapper at all — not a zero-duration animation.
 */
export default function Reveal({ children, className = '', index = 0 }: RevealProps) {
  const prefersReducedMotion = useReducedMotion();

  if (prefersReducedMotion === true) {
    return <div className={className}>{children}</div>;
  }

  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y: 22 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: '-60px' }}
      transition={{ duration: 0.5, delay: index * 0.06, ease: [0.22, 1, 0.36, 1] }}
    >
      {children}
    </motion.div>
  );
}
