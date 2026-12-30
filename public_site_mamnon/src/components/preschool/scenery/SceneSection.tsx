"use client";

import React, { useEffect, useRef, useState } from "react";
import { PRESCHOOL_BACKGROUNDS, type PreschoolBgKey } from "@/preschool/backgroundMap";
import { LivingSkyDiorama } from "./LivingSkyDiorama";
import { LivingMeadowDiorama } from "./LivingMeadowDiorama";
import { LivingUndergroundDiorama } from "./LivingUndergroundDiorama";

export interface SceneSectionProps {
  id?: string;
  bgKey: PreschoolBgKey;
  ambientLayer?: React.ReactNode;
  foregroundLayer?: React.ReactNode;
  className?: string;
  contentClassName?: string;
  ariaLabel?: string;
  children: React.ReactNode;
}

/**
 * Multi-Layer Animated Diorama Scene Container:
 * Renders pure razor-sharp 60fps animated vector panoramas (Radiant Sun & Flying Bird Flocks ->
 * Walking Water Buffalo & Kindergarten Teacher/Kids -> Subterranean Headlamp Mole Tunnels)
 * with ZERO static AI raster look, automatically pausing animations when scrolled out of view.
 */
export function SceneSection({
  id,
  bgKey,
  ambientLayer,
  foregroundLayer,
  className = "",
  contentClassName = "",
  ariaLabel,
  children,
}: SceneSectionProps) {
  const cfg = PRESCHOOL_BACKGROUNDS[bgKey];
  const sectionRef = useRef<HTMLElement | null>(null);
  const [inView, setInView] = useState(Boolean(cfg.eager));

  useEffect(() => {
    const el = sectionRef.current;
    if (!el || typeof IntersectionObserver === "undefined") {
      setInView(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          setInView(entry.isIntersecting);
        }
      },
      { rootMargin: "220px 0px" }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  return (
    <section
      ref={sectionRef}
      id={id}
      aria-label={ariaLabel}
      data-pk-realm={cfg.realm}
      data-pk-inview={inView ? "true" : "false"}
      className={`pk-scene ${cfg.sceneClass} ${className}`}
    >
      {/* Layer 1: Live Animated Multi-Plane World Diorama (NOT a static AI image!) */}
      <div className="pk-scene__bg" aria-hidden="true">
        {renderLivingDioramaForKey(bgKey)}
      </div>

      {/* Layer 2 & 3: Custom section ambient accents */}
      {ambientLayer && (
        <div className="pk-scene__ambient" aria-hidden="true">
          {ambientLayer}
        </div>
      )}

      {/* Layer 4: Accessible Editorial & Interactive Content */}
      <div className={`pk-scene__content ${contentClassName}`}>{children}</div>

      {/* Layer 5: Foreground details */}
      {foregroundLayer && (
        <div className="pk-scene__foreground" aria-hidden="true">
          {foregroundLayer}
        </div>
      )}
    </section>
  );
}

function renderLivingDioramaForKey(bgKey: PreschoolBgKey): React.ReactNode {
  switch (bgKey) {
    case "bg01_sky_hero":
      return <LivingSkyDiorama variant="hero" />;
    case "bg02_sky_about":
      return <LivingSkyDiorama variant="horizon" />;
    case "bg03_ground_products":
      return <LivingMeadowDiorama scene="pasture" />;
    case "bg04_ground_benefits":
      return <LivingMeadowDiorama scene="playground" />;
    case "bg05_ground_stories":
      return <LivingMeadowDiorama scene="forest" />;
    case "bg06_underground_discovery":
      return <LivingUndergroundDiorama deep={false} />;
    case "bg07_underground_footer":
      return <LivingUndergroundDiorama deep />;
  }
}
