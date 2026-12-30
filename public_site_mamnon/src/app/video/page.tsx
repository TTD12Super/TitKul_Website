import type { Metadata } from "next";
import { VideoLibraryPage } from "@/components/VideoLibraryPage";
import { getVideos } from "@/lib/publicApi";
import { getPublicLanguage } from "@/lib/language";

export const metadata: Metadata = {
  title: "Rạp chiếu phim Video",
  description: "Xem video giới thiệu mô hình chuyển đổi số trường học và hướng dẫn sử dụng giải pháp TITKUL Mầm non.",
  alternates: { canonical: "/video" },
};

type SearchParams = Promise<{ p?: string | string[] }>;

export default async function VideoRoute({ searchParams }: { searchParams: SearchParams }) {
  const language = await getPublicLanguage();
  const params = await searchParams;
  const pageValue = Array.isArray(params.p) ? params.p[0] : params.p;
  const parsedPage = Number.parseInt(pageValue ?? "1", 10);
  const page = Number.isFinite(parsedPage) && parsedPage > 0 ? parsedPage : 1;
  try {
    const data = await getVideos(page, 10, language);
    return <VideoLibraryPage items={data.items} total={data.total} page={page} />;
  } catch {
    return <VideoLibraryPage items={[]} total={0} page={page} />;
  }
}
