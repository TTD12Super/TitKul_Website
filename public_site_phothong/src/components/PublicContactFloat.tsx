import type { PublicSiteConfig } from "@/lib/publicApi";

function digitsOnly(value?: string): string {
  return (value ?? "").replace(/\D/g, "").slice(0, 20);
}

export function PublicContactFloat({ config }: { config: PublicSiteConfig | null }) {
  const hotline = config?.hotline?.trim() ?? "";
  const phoneDigits = digitsOnly(hotline);
  const zaloDigits = digitsOnly(config?.zalo);
  if (!phoneDigits && !zaloDigits) return null;

  return (
    <div className="tk-floatbtn" aria-label="Liên hệ nhanh">
      {phoneDigits && (
        <a className="tk-float tk-float-phone" href={`tel:${phoneDigits}`} title={`Gọi ${hotline}`} aria-label={`Gọi ${hotline}`}>
          <i className="fas fa-phone-alt" aria-hidden="true" />
          <span className="tk-float-label">{hotline}</span>
        </a>
      )}
      {zaloDigits && (
        <a className="tk-float tk-float-zalo" href={`https://zalo.me/${zaloDigits}`} target="_blank" rel="nofollow" title="Chat Zalo" aria-label="Chat Zalo">
          <i className="fas fa-comment-dots" aria-hidden="true" />
          <span className="tk-float-label">Chat Zalo</span>
        </a>
      )}
    </div>
  );
}
