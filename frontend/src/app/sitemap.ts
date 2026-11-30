import type { MetadataRoute } from "next";
import { loadPublicSubjects, loadPublicTestSets, loadPublicTopics } from "@/lib/publicTopics";

// Har so'rovda chiziladi; backend javobi lib/publicTopics da 1 soat keshlanadi. Build paytida
// backend yo'q — sahifa bo'sh ro'yxat bilan keshlanib qolmasin.
export const dynamic = "force-dynamic";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const baseUrl = "https://ilmildizi.uz";
  const now = new Date();

  const routes = [
    { path: "", priority: 1.0, changeFrequency: "daily" as const },
    { path: "/milliy-sertifikat", priority: 0.95, changeFrequency: "daily" as const },
    { path: "/dtm-test", priority: 0.95, changeFrequency: "daily" as const },
    { path: "/fanlar", priority: 0.95, changeFrequency: "weekly" as const },
    { path: "/testlar", priority: 0.9, changeFrequency: "weekly" as const },
    { path: "/mavzular", priority: 0.9, changeFrequency: "weekly" as const },
    { path: "/cefr", priority: 0.9, changeFrequency: "weekly" as const },
    { path: "/faq", priority: 0.8, changeFrequency: "monthly" as const },
    { path: "/mentor", priority: 0.9, changeFrequency: "weekly" as const },
    { path: "/flashcards", priority: 0.85, changeFrequency: "weekly" as const },
    { path: "/battles", priority: 0.8, changeFrequency: "weekly" as const },
    { path: "/leaderboard", priority: 0.8, changeFrequency: "daily" as const },
    { path: "/feed", priority: 0.75, changeFrequency: "daily" as const },
    { path: "/games/map", priority: 0.7, changeFrequency: "weekly" as const },
    { path: "/games/timeline", priority: 0.7, changeFrequency: "weekly" as const },
    { path: "/games/character", priority: 0.7, changeFrequency: "weekly" as const },
  ];

  // Ochiq mavzu sahifalari (GEO): ChatGPT va qidiruv tizimlari shu sahifalardan o'quvchi olib keladi.
  const subjects = (await loadPublicSubjects()).map((s) => ({
    path: `/fanlar/${s.slug}`, priority: 0.9, changeFrequency: "weekly" as const,
  }));
  const testsets = (await loadPublicTestSets()).map((t) => ({
    path: `/testlar/${t.slug}`, priority: 0.8, changeFrequency: "weekly" as const,
  }));
  const topics = (await loadPublicTopics()).map((t) => ({
    path: `/mavzular/${t.slug}`, priority: 0.8, changeFrequency: "weekly" as const,
  }));

  return [...routes, ...subjects, ...testsets, ...topics].map((route) => ({
    url: `${baseUrl}${route.path}`,
    lastModified: now,
    changeFrequency: route.changeFrequency,
    priority: route.priority,
  }));
}
