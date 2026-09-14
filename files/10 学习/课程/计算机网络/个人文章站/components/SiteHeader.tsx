import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="site-header">
      <div className="nav-shell shell">
        <Link className="brand" href="/" aria-label="片刻集首页">
          <span className="brand-mark" aria-hidden="true">片</span>
          <span>片刻集</span>
        </Link>
        <nav className="nav-links" aria-label="主要导航">
          <Link href="/">首页</Link>
          <Link href="/archive">归档</Link>
          <Link href="/about">关于</Link>
        </nav>
      </div>
    </header>
  );
}
