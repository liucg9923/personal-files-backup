import type { Metadata } from "next";
import Link from "next/link";
import { NoteCard } from "@/components/NoteCard";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { articles } from "@/lib/articles";

export const metadata: Metadata = {
  title: "首页",
  description:
    "把日常里那些一闪而过的念头，认真地写下来，放在一个可以慢慢回看的地方。",
};

export default function Home() {
  const featured = articles[0];

  return (
    <>
      <SiteHeader />
      <main>
        <section className="hero shell">
          <div className="hero-copy">
            <p className="eyebrow">A QUIET PLACE FOR NOTES</p>
            <h1>
              把微小的念头，
              <br />
              <em>好好放下。</em>
            </h1>
            <p className="hero-intro">
              这里收藏一些小作文、片刻和未完的句子。
              <br />
              不追赶热闹，只记录当时真实的心情。
            </p>
            <div className="hero-actions">
              <Link className="primary-link" href={`/notes/${featured.slug}`}>
                读最新一篇
                <span aria-hidden="true">↗</span>
              </Link>
              <Link className="text-link" href="/archive">
                查看全部文章
              </Link>
            </div>
          </div>

          <aside className="hero-note" aria-label="网站寄语">
            <span className="paper-clip" aria-hidden="true" />
            <p className="note-date">写于 2026 · 盛夏</p>
            <p className="note-quote">
              “日子会往前走，
              <br />
              文字替我们留在原地。”
            </p>
            <div className="note-line" />
            <p className="note-sign">片刻集</p>
          </aside>
        </section>

        <section className="recent-section shell" aria-labelledby="recent-title">
          <div className="section-heading">
            <div>
              <p className="eyebrow">RECENT NOTES</p>
              <h2 id="recent-title">最近写下</h2>
            </div>
            <Link className="archive-link" href="/archive">
              全部归档 <span aria-hidden="true">→</span>
            </Link>
          </div>

          <div className="notes-list">
            {articles.slice(0, 4).map((article, index) => (
              <NoteCard
                article={article}
                featured={index === 0}
                key={article.slug}
              />
            ))}
          </div>
        </section>

        <section className="promise shell">
          <p className="eyebrow">WHY THIS PLACE EXISTS</p>
          <div className="promise-grid">
            <h2>一处属于自己的，<br />不会被时间线冲走的地方。</h2>
            <p>
              每篇文章都有独立链接。它们可以被分享、被收藏，也可以在许多年后重新打开。
              原文保留为 Markdown，PDF 则作为附件陪在正文旁边。
            </p>
          </div>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
