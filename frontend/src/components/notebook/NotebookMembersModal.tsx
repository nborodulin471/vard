import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { NotebookMember, NotebookRole } from "../../types/collaborationAccess";

interface NotebookMembersModalProps {
  isOpen: boolean;
  notebookTitle: string | null;
  members: NotebookMember[];
  currentUserId: number | null;
  canManage: boolean;
  isLoading: boolean;
  isSaving: boolean;
  error: string | null;
  onClose: () => void;
  onInvite: (email: string, role: Exclude<NotebookRole, "owner">) => Promise<void>;
  onChangeRole: (userId: number, role: Exclude<NotebookRole, "owner">) => Promise<void>;
}

export const NotebookMembersModal = ({
  isOpen,
  notebookTitle,
  members,
  currentUserId,
  canManage,
  isLoading,
  isSaving,
  error,
  onClose,
  onInvite,
  onChangeRole,
}: NotebookMembersModalProps): JSX.Element | null => {
  const { t } = useTranslation();
  const [email, setEmail] = useState("");
  const [inviteRole, setInviteRole] = useState<Exclude<NotebookRole, "owner">>("editor");
  const [localError, setLocalError] = useState<string | null>(null);

  const title = useMemo(() => {
    if (!notebookTitle) {
      return t("membersModal.title");
    }
    return t("membersModal.titleWithName", { name: notebookTitle });
  }, [notebookTitle, t]);

  if (!isOpen) {
    return null;
  }

  const handleInvite = async (): Promise<void> => {
    const normalizedEmail = email.trim().toLowerCase();
    if (!normalizedEmail) {
      setLocalError(t("membersModal.enterEmail"));
      return;
    }

    setLocalError(null);
    await onInvite(normalizedEmail, inviteRole);
    setEmail("");
  };

  return (
    <div className="modalOverlay" role="presentation" onClick={onClose}>
      <section className="modalCard" role="dialog" aria-modal="true" aria-label={t("membersModal.title")} onClick={(event) => event.stopPropagation()}>
        <div className="sectionRow">
          <h2>{title}</h2>
          <button type="button" onClick={onClose}>
            {t("common.close")}
          </button>
        </div>

        {canManage ? (
          <div className="memberInviteRow">
            <input
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder={t("membersModal.invitePlaceholder")}
            />
            <select
              value={inviteRole}
              onChange={(event) => setInviteRole(event.target.value as Exclude<NotebookRole, "owner">)}
            >
              <option value="editor">{t("membersModal.roles.editor")}</option>
              <option value="viewer">{t("membersModal.roles.viewer")}</option>
            </select>
            <button type="button" onClick={() => void handleInvite()} disabled={isSaving}>
              {t("membersModal.invite")}
            </button>
          </div>
        ) : (
          <p className="secondaryLine">{t("membersModal.ownerOnly")}</p>
        )}

        {isLoading ? <p className="secondaryLine">{t("membersModal.loadingMembers")}</p> : null}
        {!isLoading && members.length === 0 ? <p className="secondaryLine">{t("membersModal.noMembers")}</p> : null}

        <ul className="memberList">
          {members.map((member) => {
            const isSelf = currentUserId === member.user_id;
            const canEditRole = canManage && member.role !== "owner" && !isSelf;
            return (
              <li key={`${member.notebook_id}-${member.user_id}`}>
                <div>
                  <strong>{member.name}</strong>
                  <p className="secondaryLine">
                    {member.email}
                    {isSelf ? ` (${t("membersModal.you")})` : ""}
                  </p>
                </div>

                {canEditRole ? (
                  <select
                    value={member.role}
                    onChange={(event) =>
                      void onChangeRole(member.user_id, event.target.value as Exclude<NotebookRole, "owner">)
                    }
                    disabled={isSaving}
                  >
                    <option value="editor">{t("membersModal.roles.editor")}</option>
                    <option value="viewer">{t("membersModal.roles.viewer")}</option>
                  </select>
                ) : (
                  <span className={`roleBadge role-${member.role}`}>{t(`membersModal.roles.${member.role}`)}</span>
                )}
              </li>
            );
          })}
        </ul>

        {localError ? <p className="errorLine">{localError}</p> : null}
        {error ? <p className="errorLine">{error}</p> : null}
      </section>
    </div>
  );
};

