import { forwardRef, type ComponentPropsWithoutRef } from "react";
import "./primitives.css";

type ButtonVariant = "primary" | "outline" | "quiet" | "dispatch";
type ButtonProps = ComponentPropsWithoutRef<"button"> & { variant?: ButtonVariant };

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "primary", type = "button", className, ...props }, ref,
) {
  return <button ref={ref} type={type} className={["ui-button", `ui-button-${variant}`, className].filter(Boolean).join(" ")} {...props} />;
});

type Tone = "neutral" | "info" | "success" | "warning" | "critical";
type BadgeProps = ComponentPropsWithoutRef<"span"> & { tone?: Tone };
export function Badge({ tone = "neutral", className, ...props }: BadgeProps) {
  return <span className={["ui-badge", `ui-tone-${tone}`, className].filter(Boolean).join(" ")} {...props} />;
}

type NoticeProps = ComponentPropsWithoutRef<"div"> & { tone?: Tone };
export function Notice({ tone = "info", className, ...props }: NoticeProps) {
  return <div className={["ui-notice", `ui-tone-${tone}`, className].filter(Boolean).join(" ")} {...props} />;
}
