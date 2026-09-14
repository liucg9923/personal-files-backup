import Link from "next/link";
import type { Article } from "@/lib/articles";
import { formatDate } from "@/lib/articles";

export function NoteCard({
  article,
  featured = false,
}: {
  article: Article;
  featured?: boolean;
}) {
  return (
    <Link className="note-card" href={`/notes/${article.slug}`}>
      <time dateTime={article.date}>{formatDate(article.date)}</time>
      <div>
        <span className="card-tag">
          {featured ? "NEW · " : ""}
          {article.tags[0] ?? "随笔"}
        </span>
        <h3>{article.title}</h3>
        <p>{article.excerpt}</p>
      </div>
      <span className="note-arrow" aria-hidden="true">↗</span>
    </Link>
  );
}
