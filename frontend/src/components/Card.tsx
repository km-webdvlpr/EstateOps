import type { ReactNode } from "react";

type CardProps = {
  title?: string;
  subtitle?: string;
  rightSlot?: ReactNode;
  children: ReactNode;
  className?: string;
};

export function Card({ title, subtitle, rightSlot, children, className }: CardProps) {
  return (
    <section className={`card ${className ?? ""}`.trim()}>
      {(title || subtitle || rightSlot) && (
        <header className="card-header">
          <div>
            {title && <h3 className="card-title">{title}</h3>}
            {subtitle && <p className="card-subtitle">{subtitle}</p>}
          </div>
          {rightSlot && <div>{rightSlot}</div>}
        </header>
      )}
      <div className="card-body">{children}</div>
    </section>
  );
}
