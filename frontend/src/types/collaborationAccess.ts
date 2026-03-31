export type NotebookRole = "owner" | "editor" | "viewer";

export interface NotebookMember {
  notebook_id: number;
  user_id: number;
  email: string;
  name: string;
  role: NotebookRole;
  created_at: string;
}

export interface InviteNotebookMemberPayload {
  email: string;
  role: Exclude<NotebookRole, "owner">;
}

export interface UpdateNotebookMemberRolePayload {
  role: Exclude<NotebookRole, "owner">;
}
