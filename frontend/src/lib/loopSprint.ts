/**
 * Learning loop sprint navbati: asl savollar + xato javobdan keyin qo'shiladigan "qasos" nusxalari.
 *
 * Sprint ro'yxat oxirigacha davom etadi — hamma asl savolga javob berilmaguncha tugamaydi.
 * Ilgari sprint ro'yxatdagi 12-pozitsiyada to'xtardi: qasos nusxalari asl savollarni chetga
 * surardi va ko'p xato qilgan o'quvchi 3–5 ta noyob javob bilan qolib, mukofot shartidan
 * (serverda >= 6 noyob javob) yiqilardi. Har savolga ko'pi bilan bitta qasos — ro'yxat cheklangan
 * (asl savollar sonining 2 baravari).
 */
export type SprintItem = { id: number; isRevenge?: boolean };

const REVENGE_OFFSET = 3;

/** Xato javobdan keyin `question` ning qasos nusxasini `index + 3` ga qo'yadi. Qasos nusxasining o'zi
 *  yoki allaqachon navbatda nusxasi bor savol uchun ro'yxat o'zgarmaydi. */
export function queueRevenge<T extends SprintItem>(list: T[], index: number, question: T, revenge: T): T[] {
  if (question.isRevenge || list.some((q) => q.isRevenge && q.id === question.id)) return list;
  const next = [...list];
  next.splice(Math.min(next.length, index + REVENGE_OFFSET), 0, revenge);
  return next;
}

/** Sarlavha uchun: nechanchi asl savol (qasos nusxasida — u qaytarayotgan savolgacha) va jami asl savollar. */
export function sprintProgress(list: SprintItem[], index: number): { position: number; total: number } {
  const total = list.filter((q) => !q.isRevenge).length;
  const position = list.slice(0, index + 1).filter((q) => !q.isRevenge).length;
  return { position: Math.max(1, Math.min(position, total)), total };
}
