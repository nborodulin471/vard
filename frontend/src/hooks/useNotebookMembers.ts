import { useCallback, useEffect, useMemo, useState } from "react";
import {
  inviteNotebookMemberRequest,
  listNotebookMembersRequest,
  updateNotebookMemberRoleRequest,
} from "../api/notebookMembersApi";
import type { InviteNotebookMemberPayload, NotebookMember, NotebookRole } from "../types/collaborationAccess";

const roleWeight: Record<NotebookRole, number> = {
  owner: 0,
  editor: 1,
  viewer: 2,
};

const sortMembers = (members: NotebookMember[]): NotebookMember[] => {
  return [...members].sort((left, right) => {
    const roleDiff = roleWeight[left.role] - roleWeight[right.role];
    if (roleDiff !== 0) {
      return roleDiff;
    }
    return left.email.localeCompare(right.email);
  });
};

export const useNotebookMembers = (notebookId: number | null) => {
  const [members, setMembers] = useState<NotebookMember[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadMembers = useCallback(async (): Promise<void> => {
    if (notebookId === null) {
      setMembers([]);
      setError(null);
      return;
    }

    setIsLoading(true);
    try {
      const response = await listNotebookMembersRequest(notebookId);
      setMembers(sortMembers(response));
      setError(null);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Failed to load notebook members");
    } finally {
      setIsLoading(false);
    }
  }, [notebookId]);

  useEffect(() => {
    void loadMembers();
  }, [loadMembers]);

  const inviteMember = useCallback(
    async (payload: InviteNotebookMemberPayload): Promise<NotebookMember | null> => {
      if (notebookId === null) {
        return null;
      }

      setIsSaving(true);
      try {
        const member = await inviteNotebookMemberRequest(notebookId, payload);
        setMembers((prev) => {
          const withoutTarget = prev.filter((item) => item.user_id !== member.user_id);
          return sortMembers([member, ...withoutTarget]);
        });
        setError(null);
        return member;
      } catch (inviteError) {
        setError(inviteError instanceof Error ? inviteError.message : "Failed to invite member");
        return null;
      } finally {
        setIsSaving(false);
      }
    },
    [notebookId],
  );

  const updateRole = useCallback(
    async (userId: number, role: Exclude<NotebookRole, "owner">): Promise<NotebookMember | null> => {
      if (notebookId === null) {
        return null;
      }

      const previousRole = members.find((member) => member.user_id === userId)?.role ?? null;
      setMembers((current) =>
        sortMembers(current.map((member) => (member.user_id === userId ? { ...member, role } : member))),
      );

      setIsSaving(true);
      try {
        const updated = await updateNotebookMemberRoleRequest(notebookId, userId, { role });
        setMembers((current) =>
          sortMembers(current.map((member) => (member.user_id === userId ? updated : member))),
        );
        setError(null);
        return updated;
      } catch (updateError) {
        if (previousRole !== null) {
          setMembers((current) =>
            sortMembers(
              current.map((member) => {
                if (member.user_id !== userId || member.role !== role) {
                  return member;
                }
                return { ...member, role: previousRole };
              }),
            ),
          );
        }
        setError(updateError instanceof Error ? updateError.message : "Failed to update member role");
        return null;
      } finally {
        setIsSaving(false);
      }
    },
    [members, notebookId],
  );

  return useMemo(
    () => ({
      members,
      isLoading,
      isSaving,
      error,
      loadMembers,
      inviteMember,
      updateRole,
    }),
    [members, isLoading, isSaving, error, loadMembers, inviteMember, updateRole],
  );
};
