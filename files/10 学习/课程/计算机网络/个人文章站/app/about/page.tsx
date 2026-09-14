import type { Metadata } from "next";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";

export const metadata: Metadata = {
  title: "关于这里",
  description: "关于片刻集，以及为什么要建立一处属于自己的文字空间。",
};

export default function AboutPage() {
  return (
    <>
      <SiteHeader />
      <main className="page-main">
        <section className="page-intro shell">
          <p className="eyebrow">ABOUT THIS PLACE</p>
          <h1>关于这里</h1>
          <p>这是一处安静的个人空间，用来保存小作文、感悟，以及生活里不想忘记的片刻。</p>
        </section>

        <section className="about-card shell">
          <div className="about-copy">
            <p>
              我希望文字不只在时间线里短暂地出现。它们应该拥有自己的地址，
              可以被分享给朋友，也可以在多年以后重新打开。
            </p>
            <p>
              网站里的文章以 Markdown 为原稿，自动变成适合手机阅读的网页。
              如果一篇文章还有精心排版的 PDF，它也会作为原稿附件保留下来。
            </p>
            <p>
              这里暂时不做评论和点赞。比起数字，我更在意一次安静、完整的阅读。
            </p>
          </div>
          <aside className="about-aside">
            <h2>片刻集</h2>
            <dl>
              <div>
                <dt>内容</dt>
                <dd>随笔 · 感悟 · 小作文</dd>
              </div>
              <div>
                <dt>格式</dt>
                <dd>Markdown · PDF</dd>
              </div>
              <div>
                <dt>更新</dt>
                <dd>不定期，想写的时候</dd>
              </div>
            </dl>
          </aside>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}
