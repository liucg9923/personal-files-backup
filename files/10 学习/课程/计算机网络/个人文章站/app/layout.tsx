import type { Metadata } from "next";
import { headers } from "next/headers";
import "./globals.css";

export async function generateMetadata(): Promise<Metadata> {
  const requestHeaders = await headers();
  const host =
    requestHeaders.get("x-forwarded-host") ??
    requestHeaders.get("host") ??
    "localhost:3000";
  const protocol =
    requestHeaders.get("x-forwarded-proto") ??
    (host.startsWith("localhost") ? "http" : "https");
  const origin = `${protocol}://${host}`;

  return {
    metadataBase: new URL(origin),
    title: {
      default: "片刻集｜把微小的念头好好放下",
      template: "%s｜片刻集",
    },
    description:
      "一处安静的个人随笔空间，收藏生活里的小作文、片刻和未完的句子。",
    openGraph: {
      type: "website",
      locale: "zh_CN",
      siteName: "片刻集",
      title: "片刻集｜把微小的念头好好放下",
      description:
        "一处安静的个人随笔空间，收藏生活里的小作文、片刻和未完的句子。",
      images: [
        {
          url: `${origin}/og.png`,
          width: 1200,
          height: 630,
          alt: "片刻集，一处安静的个人随笔空间",
        },
      ],
    },
    twitter: {
      card: "summary_large_image",
      title: "片刻集｜把微小的念头好好放下",
      description:
        "一处安静的个人随笔空间，收藏生活里的小作文、片刻和未完的句子。",
      images: [`${origin}/og.png`],
    },
  };
}

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
