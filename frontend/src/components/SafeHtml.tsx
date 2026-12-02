'use client';

import DOMPurify from 'dompurify';

interface SafeHtmlProps {
  html: string | null | undefined;
  as?: keyof React.JSX.IntrinsicElements;
  className?: string;
}

/** Sanitizes HTML via DOMPurify before rendering. Drop-in replacement for
 *  dangerouslySetInnerHTML on user-generated content (question bodies,
 *  explanations, rich text from CKEditor). */
export default function SafeHtml({ html, as: Tag = 'div', className }: SafeHtmlProps) {
  if (!html) return null;
  const clean = typeof window !== 'undefined'
    ? DOMPurify.sanitize(html, {
        ADD_TAGS: ['iframe'],
        ADD_ATTR: ['target', 'allow', 'allowfullscreen', 'frameborder'],
        FORBID_TAGS: ['script', 'style'],
        FORBID_ATTR: ['onerror', 'onload', 'onclick', 'onmouseover'],
      })
    : html;
  return <Tag className={className} dangerouslySetInnerHTML={{ __html: clean }} />;
}
