"use client";

import type { ComponentProps } from "react";

export const PUBLIC_NEWS_IMAGE_FALLBACK = "/assets/images/titkul/practical/digital-transformation-event.png";
export const PUBLIC_PRODUCT_IMAGE_FALLBACK = "/assets/images/titkul/titkul-company-logo.png";
export const PUBLIC_PRODUCT_MEDIA_FALLBACK = "/assets/images/titkul/practical/school-solution-demo.png";
export const PUBLIC_VIDEO_IMAGE_FALLBACK = "/assets/images/titkul/practical/school-training.png";

type SafeImageProps = ComponentProps<"img"> & { fallbackSrc?: string };

export function SafeImage({ fallbackSrc = PUBLIC_NEWS_IMAGE_FALLBACK, onError, ...props }: SafeImageProps) {
  return (
    <img
      {...props}
      onError={(event) => {
        const image = event.currentTarget;
        const currentSource = image.getAttribute("src") ?? "";
        const fallbackSource = new URL(fallbackSrc, window.location.href).href;
        if (image.src !== fallbackSource && currentSource !== fallbackSrc) {
          image.onerror = null;
          image.src = fallbackSrc;
        }
        onError?.(event);
      }}
    />
  );
}
