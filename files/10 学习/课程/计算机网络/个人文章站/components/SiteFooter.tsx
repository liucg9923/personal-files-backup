import Link from "next/link";

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="footer-shell shell">
        <p>© 2026 片刻集 · 文字会替我们记得</p>
        <p>
          <Link href="/archive">文章归档</Link>
          {" · "}
          <Link href="/about">关于这里</Link>
        </p>
      </div>
    </footer>
  );
}
