import welcomeRaw from "../content/articles/welcome.md?raw";
import keepingRaw from "../content/articles/keeping.md?raw";
import eveningRaw from "../content/articles/evening.md?raw";

export type Article = {
  slug: string;
  title: string;
  date: string;
  excerpt: string;
  tags: string[];
  content: string;
  pdf?: string;
};

function cleanValue(value: string) {
  return value.trim().replace(/^["']|["']$/g, "");
}

function parseArticle(slug: string, raw: string): Article {
  const match = raw.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$/);

  if (!match) {
    throw new Error(`文章 ${slug} 缺少有效的 front matter`);
  }

  const metadata = Object.fromEntries(
    match[1]
      .split(/\r?\n/)
      .filter(Boolean)
      .map((line) => {
        const separator = line.indexOf(":");
        return [
          line.slice(0, separator).trim(),
          cleanValue(line.slice(separator + 1)),
        ];
      }),
  );

  const tags = (metadata.tags ?? "")
    .replace(/^\[|\]$/g, "")
    .split(",")
    .map((tag) => cleanValue(tag))
    .filter(Boolean);

  return {
    slug,
    title: metadata.title,
    date: metadata.date,
    excerpt: metadata.excerpt,
    tags,
    content: match[2].trim(),
    pdf: metadata.pdf || undefined,
  };
}

export const articles = [
  parseArticle("welcome", welcomeRaw),
  parseArticle("keeping-words", keepingRaw),
  parseArticle("summer-evening", eveningRaw),
].sort((a, b) => b.date.localeCompare(a.date));

export function getArticle(slug: string) {
  return articles.find((article) => article.slug === slug);
}

export function formatDate(date: string) {
  return new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "long",
    day: "numeric",
  }).format(new Date(`${date}T12:00:00+08:00`));
}
