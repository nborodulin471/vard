import type {
  InviteNotebookMemberPayload,
  NotebookMember,
  UpdateNotebookMemberRolePayload,
} from "../types/collaborationAccess";
import { apiGet, apiPatch, apiPost } from "./http";

export const listNotebookMembersRequest = async (notebookId: number): Promise<NotebookMember[]> => {
  return apiGet<NotebookMember[]>(`/api/v1/notebooks/${notebookId}/members`);
};

export const inviteNotebookMemberRequest = async (
  notebookId: number,
  payload: InviteNotebookMemberPayload,
): Promise<NotebookMember> => {
  return apiPost<NotebookMember, InviteNotebookMemberPayload>(`/api/v1/notebooks/${notebookId}/members/invite`, payload);
};

export const updateNotebookMemberRoleRequest = async (
  notebookId: number,
  userId: number,
  payload: UpdateNotebookMemberRolePayload,
): Promise<NotebookMember> => {
  return apiPatch<NotebookMember, UpdateNotebookMemberRolePayload>(
    `/api/v1/notebooks/${notebookId}/members/${userId}`,
    payload,
  );
};
