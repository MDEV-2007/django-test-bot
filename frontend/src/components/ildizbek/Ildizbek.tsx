'use client';

import { useEffect, useRef, useState } from 'react';
import { motion, useReducedMotion } from 'motion/react';
import type { IldizbekMood, IldizbekStage } from '@/lib/ildizbek';

/* Ildizbek maskoti.

   Rasm fayllari: `public/images/ildizbek/<mood>.webp` (8 ta kayfiyat) va
   `public/images/ildizbek/stage-<1|3|7|14>.webp` (o'sish bosqichlari), shaffof fon,
   ~512×512. Fayl hali qo'yilmagan yoki yuklanmasa, quyidagi soddalashtirilgan SVG
   chiziladi — shuning uchun rasmlar qo'shilishi bilan kod o'zgarmasdan almashadi. */

const MOOD_ALT: Record<IldizbekMood, string> = {
  happy: 'Ildizbek xursand',
  reading: "Ildizbek kitob o'qiyapti",
  missing: 'Ildizbek xafa',
  proud: 'Ildizbek g\'olib',
  resting: 'Ildizbek dam olyapti',
  surprised: 'Ildizbek hayron',
  wilted: "Ildizbek so'lib qolgan",
  comeback: 'Ildizbek qaytishga chaqiryapti',
};

/* Yuklanmagan fayllarni sessiya davomida eslab qolamiz: har renderda qayta 404 so'ralmaydi. */
const missing = new Set<string>();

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
  const [failed, setFailed] = useState(() => missing.has(src));
  const imgRef = useRef<HTMLImageElement>(null);

  useEffect(() => {
    setFailed(missing.has(src));
  }, [src]);

  // SSR'da render bo'lgan <img> gidratsiyadan oldin xato bersa, onError ishlamay qolishi mumkin.
  useEffect(() => {
    const img = imgRef.current;
    if (img && img.complete && img.naturalWidth === 0) {
      missing.add(src);
      setFailed(true);
    }
  }, [src, failed]);

  const bob = animate && !reduce && mood !== 'wilted' && !stage;

  return (
    <motion.div
      className={className}
      style={{ width: size, height: size }}
      animate={bob ? { y: [0, -size * 0.04, 0] } : undefined}
      transition={bob ? { duration: 2.6, ease: 'easeInOut', repeat: Infinity } : undefined}
    >
      {failed ? (
        <IldizbekFallback mood={mood} stage={stage} label={alt} />
      ) : (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          ref={imgRef}
          src={src}
          alt={alt}
          width={size}
          height={size}
          draggable={false}
          className="size-full select-none object-contain"
          onError={() => {
            missing.add(src);
            setFailed(true);
          }}
        />
      )}
    </motion.div>
  );
}

/* ---------- Zaxira SVG ---------- */

const C = {
  body: '#3FCB9B',
  bodyDark: '#2A9D74',
  belly: '#B4EED3',
  leaf: '#5FD9A6',
  wiltBody: '#9CC4A8',
  wiltLeaf: '#C9B26B',
  cheek: '#F7A6B5',
  ink: '#1F2D3D',
  book: '#1E6B4E',
  gold: '#FFC94D',
  petal: '#FF9EB5',
};

function IldizbekFallback({ mood, stage, label }: { mood: IldizbekMood; stage?: IldizbekStage; label: string }) {
  const wilted = !stage && mood === 'wilted';
  const body = wilted ? C.wiltBody : C.body;
  const leaf = wilted ? C.wiltLeaf : C.leaf;
  // Bosqich rasmida tana kichikroq, 14+ da gul ochiladi.
  const scale = stage ? { 1: 0.62, 3: 0.75, 7: 0.88, 14: 1 }[stage] : 1;
  const flower = stage === 14 || (!stage && mood === 'proud');
  const eyesClosed = !stage && (mood === 'resting' || mood === 'proud');
  const sleepyStage = stage === 1;

  return (
    <svg viewBox="0 0 120 120" role="img" aria-label={label} className="size-full">
      <ellipse cx="60" cy="110" rx={30 * scale} ry="4" fill="#000" opacity="0.08" />
      <g transform={`translate(60 ${108 - 44 * scale}) scale(${scale})`}>
        {/* Barglar */}
        {wilted ? (
          <>
            <path d="M0,-36 Q2,-44 -6,-48" stroke={C.bodyDark} strokeWidth="3" fill="none" strokeLinecap="round" />
            <path d="M-6,-48 Q-22,-44 -26,-24 Q-10,-32 -6,-48 Z" fill={leaf} stroke="#9C8645" strokeWidth="1.5" />
          </>
        ) : (
          <>
            <path d="M0,-34 L0,-46" stroke={C.bodyDark} strokeWidth="3" strokeLinecap="round" />
            <path d="M0,-46 Q-14,-66 -32,-58 Q-20,-42 0,-46 Z" fill={leaf} stroke={C.bodyDark} strokeWidth="1.5" />
            <path d="M0,-47 Q16,-70 36,-61 Q22,-43 0,-47 Z" fill={leaf} stroke={C.bodyDark} strokeWidth="1.5" />
          </>
        )}
        {flower && (
          <g transform="translate(0 -50)">
            <circle cx="-5" cy="0" r="5" fill={C.petal} />
            <circle cx="5" cy="0" r="5" fill={C.petal} />
            <circle cx="0" cy="-5" r="5" fill={C.petal} />
            <circle cx="0" cy="5" r="5" fill={C.petal} />
            <circle cx="0" cy="0" r="3.5" fill={C.gold} />
          </g>
        )}
        {/* Oyoqlar */}
        <ellipse cx="-14" cy="38" rx="10" ry="5" fill={wilted ? C.wiltBody : C.body} stroke={C.bodyDark} strokeWidth="1.2" />
        <ellipse cx="14" cy="38" rx="10" ry="5" fill={wilted ? C.wiltBody : C.body} stroke={C.bodyDark} strokeWidth="1.2" />
        {/* Tana */}
        <ellipse cx="0" cy="2" rx="40" ry="38" fill={body} stroke={C.bodyDark} strokeWidth="1.5" />
        <ellipse cx="0" cy="16" rx="24" ry="18" fill={wilted ? '#D3E6D9' : C.belly} />
        {/* Yonoqlar */}
        <ellipse cx="-25" cy="8" rx="5.5" ry="3.5" fill={C.cheek} />
        <ellipse cx="25" cy="8" rx="5.5" ry="3.5" fill={C.cheek} />
        <Face mood={stage ? (sleepyStage ? 'resting' : 'happy') : mood} closed={eyesClosed || sleepyStage} />
        {!stage && mood === 'reading' && (
          <g>
            <rect x="-20" y="14" width="40" height="22" rx="2" fill={C.book} />
            <path d="M0,14 L0,36" stroke="#F4F1E8" strokeWidth="1.5" />
            <path d="M-6,30 Q0,20 6,30" stroke={C.leaf} strokeWidth="2" fill="none" />
          </g>
        )}
        {!stage && mood === 'surprised' && (
          <g fill="#FF9A3C">
            <rect x="44" y="-40" width="5" height="16" rx="2.5" />
            <circle cx="46.5" cy="-18" r="2.8" />
          </g>
        )}
        {!stage && mood === 'resting' && (
          <g stroke={C.bodyDark} strokeWidth="2" fill="none" strokeLinecap="round" strokeLinejoin="round">
            <path d="M34,-42 h8 l-8,8 h8" />
            <path d="M46,-54 h6 l-6,6 h6" />
          </g>
        )}
        {!stage && mood === 'proud' && (
          <g fill={C.gold}>
            <path d="M-50,-30 l2,6 6,2 -6,2 -2,6 -2,-6 -6,-2 6,-2 Z" />
            <path d="M50,-14 l1.5,4.5 4.5,1.5 -4.5,1.5 -1.5,4.5 -1.5,-4.5 -4.5,-1.5 4.5,-1.5 Z" />
          </g>
        )}
      </g>
    </svg>
  );
}

function Face({ mood, closed }: { mood: IldizbekMood; closed: boolean }) {
  const ink = C.ink;
  const eyes = closed ? (
    <g stroke={ink} strokeWidth="2.6" fill="none" strokeLinecap="round">
      <path d={mood === 'resting' ? 'M-21,-6 Q-14,-1 -7,-6' : 'M-21,-4 Q-14,-11 -7,-4'} />
      <path d={mood === 'resting' ? 'M7,-6 Q14,-1 21,-6' : 'M7,-4 Q14,-11 21,-4'} />
    </g>
  ) : mood === 'wilted' || mood === 'missing' ? (
    <g>
      <circle cx="-14" cy="-4" r="7" fill="#fff" />
      <circle cx="14" cy="-4" r="7" fill="#fff" />
      <circle cx="-14" cy="-2" r="4" fill={ink} />
      <circle cx="14" cy="-2" r="4" fill={ink} />
      <path d="M-22,-14 L-8,-10 M22,-14 L8,-10" stroke={ink} strokeWidth="2" strokeLinecap="round" />
    </g>
  ) : (
    <g>
      <circle cx="-14" cy="-6" r={mood === 'surprised' ? 9.5 : 8.5} fill="#fff" />
      <circle cx="14" cy="-6" r={mood === 'surprised' ? 9.5 : 8.5} fill="#fff" />
      <circle cx="-13" cy="-7" r="4.5" fill={ink} />
      <circle cx="15" cy="-7" r="4.5" fill={ink} />
      <circle cx="-11.5" cy="-9" r="1.6" fill="#fff" />
      <circle cx="16.5" cy="-9" r="1.6" fill="#fff" />
    </g>
  );

  let mouth: React.ReactNode;
  if (mood === 'surprised') {
    mouth = <ellipse cx="0" cy="10" rx="4.5" ry="5.5" fill={ink} />;
  } else if (mood === 'wilted' || mood === 'missing') {
    mouth = <path d="M-7,13 Q0,7 7,13" stroke={ink} strokeWidth="2.4" fill="none" strokeLinecap="round" />;
  } else if (mood === 'resting') {
    mouth = <path d="M-4,10 Q0,12 4,10" stroke={ink} strokeWidth="2.2" fill="none" strokeLinecap="round" />;
  } else if (mood === 'proud' || mood === 'comeback' || mood === 'happy') {
    mouth = (
      <g>
        <path d="M-9,6 Q0,20 9,6 Z" fill={ink} />
        <ellipse cx="0" cy="12" rx="4" ry="2.4" fill="#F27B8C" />
      </g>
    );
  } else {
    mouth = <path d="M-8,7 Q0,15 8,7" stroke={ink} strokeWidth="2.4" fill="none" strokeLinecap="round" />;
  }

  return (
    <g>
      {eyes}
      {mouth}
    </g>
  );
}
