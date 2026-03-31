import { useTranslation } from "react-i18next";

type VardLogoSize = "sm" | "md" | "lg";

interface VardLogoProps {
  size?: VardLogoSize;
  showText?: boolean;
  className?: string;
}

export const VardLogo = ({ size = "md", showText = true, className = "" }: VardLogoProps): JSX.Element => {
  const { t } = useTranslation();
  const rootClassName = ["vardBrand", `vardBrand-${size}`, className].filter(Boolean).join(" ");

  return (
    <div className={rootClassName}>
      <div className="vardBrandMarkWrap">
        <img className="vardBrandMark" src="/assets/vard-logo.png" alt="Vard logo" />
      </div>
      {showText ? (
        <div className="vardBrandText">
          <span className="vardBrandTitle">{t("brand.title")}</span>
          <span className="vardBrandSubtitle">{t("brand.vardBrandSubtitle")}</span>
        </div>
      ) : null}
    </div>
  );
};
