/** BKT foizi hali ishonchli emas (audit LI-07: AUC 0.54): o'quvchiga foiz emas, 3 daraja.
 *  Model qayta moslanib, oddiy o'rtachadan yaxshi bashorat qilgandagina foizga qaytiladi. */
export type MasteryLevel = 'good' | 'mid' | 'weak';

export const masteryLevel = (pct: number): MasteryLevel => (pct >= 70 ? 'good' : pct >= 40 ? 'mid' : 'weak');

export const MASTERY_LABEL: Record<MasteryLevel, string> = { good: 'Yaxshi', mid: "O'rta", weak: 'Kam' };
