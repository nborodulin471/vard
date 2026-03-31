import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../auth/AuthContext";
import { VardLogo } from "../brand/VardLogo";

const getUserInitials = (value: string): string => {
  const parts = value
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2);
  if (parts.length === 0) {
    return "U";
  }
  return parts.map((part) => part[0]?.toUpperCase() ?? "").join("");
};

interface AppHeaderProps {
  title: string;
  subtitle?: string;
  onManageMembers?: (() => void) | null;
}

export const AppHeader = ({ title, subtitle, onManageMembers = null }: AppHeaderProps): JSX.Element => {
  const { user, logout } = useAuth();
  const { t, i18n } = useTranslation();
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement | null>(null);
  const avatarInitials = useMemo(() => {
    const fallback = user?.email ?? "user";
    const value = user?.name ?? fallback;
    return getUserInitials(value);
  }, [user?.email, user?.name]);

  useEffect(() => {
    if (!isMenuOpen) {
      return;
    }

    const handleOutsideClick = (event: MouseEvent): void => {
      if (!menuRef.current) {
        return;
      }
      if (event.target instanceof Node && menuRef.current.contains(event.target)) {
        return;
      }
      setIsMenuOpen(false);
    };

    document.addEventListener("mousedown", handleOutsideClick);
    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
    };
  }, [isMenuOpen]);

  return (
    <header className="appHeader">
      <div className="appHeaderLeft">
        <Link to="/projects" className="appHeaderHomeLink" title={t("header.projects")} aria-label={t("header.projects")}>
          <VardLogo size="sm" showText={false} />
          <div>
            <h1>{title}</h1>
            {subtitle ? <p>{subtitle}</p> : null}
          </div>
        </Link>
      </div>
      <div className="headerMenuRoot" ref={menuRef}>
        <button type="button" className="headerAvatarButton" onClick={() => setIsMenuOpen((prev) => !prev)}>
          <span className="headerAvatar">{avatarInitials}</span>
        </button>
        {isMenuOpen ? (
          <div className="headerDropdown">
            {user ? <span className="headerUser">{user.email}</span> : null}

            <label className="headerLangSwitch">
              <span>{t("common.language")}</span>
              <select value={i18n.language.startsWith("ru") ? "ru" : "en"} onChange={(event) => void i18n.changeLanguage(event.target.value)}>
                <option value="ru">{t("common.russian")}</option>
                <option value="en">{t("common.english")}</option>
              </select>
            </label>

            <Link to="/projects" className="headerMenuLink" onClick={() => setIsMenuOpen(false)}>
              {t("header.projects")}
            </Link>
            {onManageMembers ? (
              <button
                type="button"
                className="headerMenuLink"
                onClick={() => {
                  setIsMenuOpen(false);
                  onManageMembers();
                }}
              >
                {t("notebookSidebar.manageMembers")}
              </button>
            ) : null}
            <button
              type="button"
              className="headerLogout"
              onClick={() => {
                setIsMenuOpen(false);
                void logout();
              }}
            >
              {t("common.logout")}
            </button>
          </div>
        ) : null}
      </div>
    </header>
  );
};
