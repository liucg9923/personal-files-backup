import type { Metadata } from "next";
import Link from "next/link";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { articles, formatDate } from "@/lib/articles";

export const metadata: Metadata = {
  title: "文章归档",
  description: "片刻集的全部文章，按时间整理。",
};

export default function ArchivePage() {
  const groups = Object.groupBy(articles, (article) => article.date.slice(0, 4));

  return (
    <>
      <SiteHeader />
      <main className="page-main">
        <section className="page-intro shell">
          <p className="eyebrow">ARCHIVE</p>
          <h1>文章归档</h1>
          <p>文字按时间安静地排在这里。想起某一年、某个片刻时，可以从这里重新走回去。</p>
        </section>

        <section className="archive shell">
          {Object.entries(groups)
            .sort(([a], [b]) => b.localeCompare(a))
            .map(([year, yearArticles]) => (
              <div className="archive-year" key={year}>
                <h2>{year}</h2>
                <div className="archive-items">
                  {yearArticles?.map((article) => (
                    <Link
                      className="archive-item"
                      href={`/notes/${article.slug}`}
                      key={article.slug}
                    >
                      <time dateTime={article.date}>
                        {formatDate(article.date).replace(`${year}年`, "")}
                      </time>
                      <h3>{article.title}</h3>
                      <span>{article.tags.join(" · ")}</span>
                    </Link>
                  ))}
                </div>
              </div>
            ))}
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
