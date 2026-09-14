import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { MarkdownBody } from "@/components/MarkdownBody";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { articles, formatDate, getArticle } from "@/lib/articles";

export function generateStaticParams() {
  return articles.map((article) => ({ slug: article.slug }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const article = getArticle(slug);

  if (!article) {
    return { title: "文章未找到" };
  }

  return {
    title: article.title,
    description: article.excerpt,
    openGraph: {
      type: "article",
      title: article.title,
      description: article.excerpt,
      publishedTime: `${article.date}T12:00:00+08:00`,
      tags: article.tags,
      images: ["/og.png"],
    },
  };
}

export default async function ArticlePage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const article = getArticle(slug);

  if (!article) {
    notFound();
  }

  return (
    <>
      <SiteHeader />
      <main className="article-main">
        <article className="article-shell">
          <Link className="article-back" href="/archive">← 返回文章归档</Link>
          <header className="article-header">
            <p className="eyebrow">{article.tags.join(" · ")}</p>
            <h1>{article.title}</h1>
            <div className="article-meta">
              <time dateTime={article.date}>{formatDate(article.date)}</time>
              <span>约 {Math.max(1, Math.ceil(article.content.length / 500))} 分钟阅读</span>
            </div>
          </header>

          <MarkdownBody source={article.content} />

          {article.pdf ? (
            <div className="pdf-card">
              <div>
                <strong>保留原始排版</strong>
                <span>这篇文章同时提供 PDF 原稿</span>
              </div>
              <a href={article.pdf} target="_blank" rel="noreferrer">
                查看 PDF ↗
              </a>
            </div>
          ) : null}

          <footer className="article-footer">
            <p>微信内阅读时，可以使用右上角的“···”把这篇文章分享给朋友或朋友圈。</p>
          </footer>
        </article>
      </main>
      <SiteFooter />
    </>
  );
}
