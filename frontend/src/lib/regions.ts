/* backend/accounts/regions.py bilan bir xil — server faqat shu qiymatlarni qabul qiladi. */
export const REGIONS = [
  'Toshkent shahri',
  'Toshkent viloyati',
  'Andijon',
  'Buxoro',
  "Farg'ona",
  'Jizzax',
  'Xorazm',
  'Namangan',
  'Navoiy',
  'Qashqadaryo',
  'Samarqand',
  'Sirdaryo',
  'Surxondaryo',
  "Qoraqalpog'iston",
] as const;

export type Region = (typeof REGIONS)[number];

export const REGION_REWARD_COINS = 5;
