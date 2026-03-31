import type { ReactNode } from "react";

interface ThreePanelLayoutProps {
  left: ReactNode;
  center: ReactNode;
  right: ReactNode;
}

export const ThreePanelLayout = ({ left, center, right }: ThreePanelLayoutProps): JSX.Element => {
  return (
    <section className="ideGrid">
      <aside className="idePanel idePanelLeft">{left}</aside>
      <main className="idePanel idePanelCenter">{center}</main>
      <aside className="idePanel idePanelRight">{right}</aside>
    </section>
  );
};
