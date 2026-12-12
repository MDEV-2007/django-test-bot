import Link from 'next/link';

/** Ochiq (SEO) sahifalar ostidagi qora chaqiriq kartasi. */
export default function PublicCta({ title, note, src }: { title: string; note: string; src: string }) {
  return (
    <section className="mt-10 rounded-[32px] bg-[#17161D] p-6 text-white">
      <h2 className="ps-display text-2xl !text-white">{title}</h2>
      <p className="mt-2 text-sm text-white/70">{note}</p>
      <div className="mt-4 grid gap-2.5 sm:grid-cols-2">
        <Link href={`/register?src=${src}`} className="rounded-full bg-[#DCD5FB] px-5 py-4 text-center text-sm font-bold text-[#17161D]">
          Bepul boshlash
        </Link>
        <a href="https://t.me/ilmildiziuz_bot" className="rounded-full bg-white/10 px-5 py-4 text-center text-sm font-bold text-white">
          Telegram bot orqali
        </a>
      </div>
    </section>
  );
}
