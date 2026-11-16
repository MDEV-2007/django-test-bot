'use client';

import { motion, useReducedMotion } from 'motion/react';
import type { IldizbekMood, IldizbekStage } from '@/lib/ildizbek';

/* Ildizbek maskoti — rasmlar `public/images/ildizbek/` da (shaffof fon, 512×512):
   8 ta kayfiyat `<mood>.webp` va o'sish bosqichlari `stage-<1|3|7|14>.webp`.
   Hammasi bitta xarakter varag'idan kesib olingan, oyoqlari pastki chiziqda tekislangan. */

const MOOD_ALT: Record<IldizbekMood, string> = {
  happy: 'Ildizbek xursand',
  reading: "Ildizbek kitob o'qiyapti",
  missing: 'Ildizbek xafa',
  proud: "Ildizbek g'olib",
  resting: 'Ildizbek dam olyapti',
  surprised: 'Ildizbek hayron',
  wilted: "Ildizbek so'lib qolgan",
  comeback: 'Ildizbek qaytishga chaqiryapti',
  hero: 'Ildizbek — IlmIldizi maskoti',
};

export default function Ildizbek({
  mood = 'happy',
  stage,
  size = 120,
  animate = true,
  className,
}: {
  mood?: IldizbekMood;
  /** Berilsa, kayfiyat o'rniga o'sish bosqichi rasmi chiziladi. */
  stage?: IldizbekStage;
  size?: number;
  animate?: boolean;
  className?: string;
}) {
  const reduce = useReducedMotion();
  const src = stage ? `/images/ildizbek/stage-${stage}.webp` : `/images/ildizbek/${mood}.webp`;
  const alt = stage ? `Ildizbek, ${stage === 14 ? '14+' : stage} kunlik bosqich` : MOOD_ALT[mood];
  const bob = animate && !reduce && mood !== 'wilted' && !stage;

  return (
    <motion.div
      className={className}
      style={{ width: size, height: size }}
      animate={bob ? { y: [0, -size * 0.04, 0] } : undefined}
      transition={bob ? { duration: 2.6, ease: 'easeInOut', repeat: Infinity } : undefined}
    >
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={src}
        alt={alt}
        width={size}
        height={size}
        decoding="async"
        draggable={false}
        className="size-full select-none object-contain"
      />
    </motion.div>
  );
}
