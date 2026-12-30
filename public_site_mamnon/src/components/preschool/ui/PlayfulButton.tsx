import React from "react";

export type ToyButtonVariant =
  | "candy-mango"
  | "candy-green"
  | "candy-ocean"
  | "candy-pink"
  | "cloud"
  | "wood"
  | "sticker";

export type ToyButtonIcon =
  | "wood-explore"
  | "phone"
  | "paw"
  | "bird-sign"
  | "toy-play"
  | "book"
  | "paper-plane"
  | "crayon-back"
  | "hot-air-balloon"
  | "candy-close"
  | "sparkle";

export interface PlayfulButtonProps {
  href?: string;
  onClick?: (event: React.MouseEvent<HTMLButtonElement | HTMLAnchorElement>) => void;
  type?: "button" | "submit" | "reset";
  disabled?: boolean;
  variant?: ToyButtonVariant;
  size?: "sm" | "md" | "lg";
  icon?: ToyButtonIcon;
  iconPosition?: "left" | "right";
  target?: string;
  rel?: string;
  ariaLabel?: string;
  name?: string;
  className?: string;
  children: React.ReactNode;
}

/**
 * Section 8 — Every button is an illustrated toy:
 * 3D Candy Buttons, Fluffy Cloud Buttons, Wooden Signpost Buttons, and Die-Cut Sticker Buttons,
 * each paired with bespoke storybook SVG illustrations & tactile press physics.
 */
export function PlayfulButton({
  href,
  onClick,
  type = "button",
  disabled = false,
  variant = "candy-mango",
  size = "md",
  icon,
  iconPosition = "left",
  target,
  rel,
  ariaLabel,
  name,
  className = "",
  children,
}: PlayfulButtonProps) {
  const sizeClass = size === "sm" ? "pk-btn--sm" : size === "lg" ? "pk-btn--lg" : "";
  const classes = `pk-btn pk-btn--${variant} ${sizeClass} ${className}`.trim();

  const inner = (
    <>
      {/* Wooden sign corner nail heads + sprouting leaf */}
      {variant === "wood" && (
        <>
          <span
            aria-hidden="true"
            className="pointer-events-none absolute left-2.5 top-2 h-2 w-2 rounded-full bg-[#ffe5b4] shadow-[inset_0_-1px_0_#5c3310]"
          />
          <span
            aria-hidden="true"
            className="pointer-events-none absolute right-2.5 top-2 h-2 w-2 rounded-full bg-[#ffe5b4] shadow-[inset_0_-1px_0_#5c3310]"
          />
          <svg
            aria-hidden="true"
            viewBox="0 0 24 20"
            className="pk-btn__peek pointer-events-none absolute -top-2.5 right-3 h-4 w-5"
          >
            <path d="M12 18 Q13 5 22 3 Q20 15 12 18 Z" fill="#8BD450" stroke="#246B35" strokeWidth="1.8" />
            <path d="M12 18 Q8 8 2 7 Q4 16 12 18 Z" fill="#40B96C" stroke="#246B35" strokeWidth="1.8" />
          </svg>
        </>
      )}

      {icon && iconPosition === "left" && (
        <span className="pk-btn__sparkle inline-flex shrink-0" aria-hidden="true">
          {renderToyIcon(icon)}
        </span>
      )}
      <span>{children}</span>
      {icon && iconPosition === "right" && (
        <span className="pk-btn__sparkle inline-flex shrink-0" aria-hidden="true">
          {renderToyIcon(icon)}
        </span>
      )}
    </>
  );

  if (href) {
    return (
      <a
        href={href}
        onClick={onClick}
        target={target}
        rel={rel}
        aria-label={ariaLabel}
        className={classes}
      >
        {inner}
      </a>
    );
  }

  return (
    <button
      type={type}
      name={name}
      disabled={disabled}
      onClick={onClick}
      aria-label={ariaLabel}
      className={classes}
    >
      {inner}
    </button>
  );
}

function renderToyIcon(icon: ToyButtonIcon): React.ReactNode {
  switch (icon) {
    case "wood-explore":
      return (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
          <path d="M4 12H18" stroke="currentColor" strokeWidth="2.8" strokeLinecap="round" />
          <path d="M13 6L20 12L13 18" stroke="currentColor" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />
          <circle cx="6" cy="7" r="2" fill="#8BD450" />
        </svg>
      );
    case "phone":
      return (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
          <path
            d="M6.5 4.5C7.4 3.6 9 3.8 9.8 5L11.1 7.1C11.7 8 11.5 9.2 10.6 9.9L9.6 10.7C10.5 12.4 11.8 13.7 13.5 14.6L14.3 13.6C15 12.7 16.2 12.5 17.1 13.1L19.2 14.4C20.4 15.2 20.6 16.8 19.7 17.7L18.4 19C16.8 20.6 14.1 20.8 11.7 19.5C8.2 17.6 6.4 15.8 4.5 12.3C3.2 9.9 3.4 7.2 5 5.6L6.5 4.5Z"
            fill="#FFFDF5"
            stroke="#5E2B00"
            strokeWidth="2"
          />
        </svg>
      );
    case "paw":
      return (
        <svg width="21" height="21" viewBox="0 0 24 24" fill="none">
          <ellipse cx="12" cy="15.5" rx="5" ry="4" fill="currentColor" />
          <circle cx="6.5" cy="10" r="2.2" fill="currentColor" />
          <circle cx="10.2" cy="7.5" r="2.2" fill="currentColor" />
          <circle cx="14.2" cy="7.5" r="2.2" fill="currentColor" />
          <circle cx="17.8" cy="10" r="2.2" fill="currentColor" />
        </svg>
      );
    case "bird-sign":
      return (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
          <ellipse cx="11" cy="13" rx="6" ry="4.8" fill="#65D5FF" stroke="#183B56" strokeWidth="1.8" />
          <polygon points="17,12 21,13.5 17,15" fill="#FFD83D" stroke="#183B56" strokeWidth="1.4" />
          <circle cx="14" cy="11.8" r="1.1" fill="#183B56" />
        </svg>
      );
    case "toy-play":
      return (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
          <circle cx="12" cy="12" r="10" fill="#FFFDF5" stroke="#B85200" strokeWidth="2" />
          <polygon points="10,8 17,12 10,16" fill="#FF6868" stroke="#9E2222" strokeWidth="1.4" strokeLinejoin="round" />
        </svg>
      );
    case "book":
      return (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
          <path d="M3 6.5L12 8.5V19.5L3 17.5V6.5Z" fill="#FFFDF5" stroke="#183B56" strokeWidth="2" strokeLinejoin="round" />
          <path d="M21 6.5L12 8.5V19.5L21 17.5V6.5Z" fill="#FFD83D" stroke="#183B56" strokeWidth="2" strokeLinejoin="round" />
        </svg>
      );
    case "paper-plane":
      return (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
          <path d="M21 4L3 11L10 14L13 21L21 4Z" fill="#FFFDF5" stroke="#183B56" strokeWidth="2" strokeLinejoin="round" />
          <path d="M21 4L10 14" stroke="#209CEE" strokeWidth="2" />
        </svg>
      );
    case "crayon-back":
      return (
        <svg width="21" height="21" viewBox="0 0 24 24" fill="none">
          <path d="M19 12C14 11.5 9 12.2 5 12" stroke="currentColor" strokeWidth="2.8" strokeLinecap="round" />
          <path d="M11 6L4.5 12L11 18" stroke="currentColor" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
    case "hot-air-balloon":
      return (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
          <path d="M12 3C7.8 3 5 6.2 5 10C5 13.4 8 15.8 9.5 17H14.5C16 15.8 19 13.4 19 10C19 6.2 16.2 3 12 3Z" fill="#FF81B5" stroke="#183B56" strokeWidth="1.8" />
          <path d="M12 3C10 3 8.8 6.2 8.8 10C8.8 13.4 10 15.8 10.6 17H13.4C14 15.8 15.2 13.4 15.2 10C15.2 6.2 14 3 12 3Z" fill="#FFD83D" />
          <rect x="9.5" y="18.5" width="5" height="3.2" rx="1" fill="#C97E3D" stroke="#183B56" strokeWidth="1.5" />
        </svg>
      );
    case "candy-close":
      return (
        <svg width="18" height="18" viewBox="0 0 20 20" fill="none">
          <path d="M5 5L15 15M15 5L5 15" stroke="currentColor" strokeWidth="2.8" strokeLinecap="round" />
        </svg>
      );
    case "sparkle":
      return (
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <path d="M12 2L14.6 9.4L22 12L14.6 14.6L12 22L9.4 14.6L2 12L9.4 9.4L12 2Z" fill="#FFD83D" stroke="#8C5300" strokeWidth="1.6" />
        </svg>
      );
  }
}
