import { Slot } from "@radix-ui/react-slot";
import { cva } from "class-variance-authority";
import { twMerge } from "tailwind-merge";
import type { ComponentProps } from "react";
const styles = cva(
  "inline-flex items-center justify-center gap-2 rounded-md font-medium transition-colors disabled:opacity-50",
  { variants: { variant: { default: "primary", outline: "secondary" } } },
);
export function Button({
  variant = "default",
  asChild = false,
  className,
  ...props
}: ComponentProps<"button"> & {
  variant?: "default" | "outline";
  asChild?: boolean;
}) {
  const Comp = asChild ? Slot : "button";
  return (
    <Comp className={twMerge(styles({ variant }), className)} {...props} />
  );
}
