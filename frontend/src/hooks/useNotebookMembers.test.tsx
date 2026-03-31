import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useNotebookMembers } from "./useNotebookMembers";
import {
  inviteNotebookMemberRequest,
  listNotebookMembersRequest,
  updateNotebookMemberRoleRequest,
} from "../api/notebookMembersApi";
import type { NotebookMember } from "../types/collaborationAccess";

vi.mock("../api/notebookMembersApi", () => ({
  inviteNotebookMemberRequest: vi.fn(),
  listNotebookMembersRequest: vi.fn(),
  updateNotebookMemberRoleRequest: vi.fn(),
}));

const mockedInviteNotebookMemberRequest = vi.mocked(inviteNotebookMemberRequest);
const mockedListNotebookMembersRequest = vi.mocked(listNotebookMembersRequest);
const mockedUpdateNotebookMemberRoleRequest = vi.mocked(updateNotebookMemberRoleRequest);

const buildMember = (overrides?: Partial<NotebookMember>): NotebookMember => ({
  notebook_id: 10,
  user_id: 1,
  email: "owner@example.com",
  name: "Owner",
  role: "owner",
  created_at: "2026-01-01T00:00:00Z",
  ...overrides,
});

describe("useNotebookMembers", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("loads and sorts members by role and email", async () => {
    mockedListNotebookMembersRequest.mockResolvedValueOnce([
      buildMember({ user_id: 3, email: "z-viewer@example.com", role: "viewer" }),
      buildMember({ user_id: 2, email: "a-editor@example.com", role: "editor" }),
      buildMember({ user_id: 1, email: "owner@example.com", role: "owner" }),
    ]);

    const { result } = renderHook(() => useNotebookMembers(10));

    await waitFor(() => {
      expect(result.current.members.map((member) => member.user_id)).toEqual([1, 2, 3]);
    });
  });

  it("adds invited member and replaces duplicate entry for the same user", async () => {
    mockedListNotebookMembersRequest.mockResolvedValueOnce([
      buildMember({ user_id: 1, email: "owner@example.com", role: "owner" }),
      buildMember({ user_id: 2, email: "user@example.com", role: "viewer" }),
    ]);
    mockedInviteNotebookMemberRequest.mockResolvedValueOnce(
      buildMember({ user_id: 2, email: "user@example.com", role: "editor", name: "Updated User" }),
    );

    const { result } = renderHook(() => useNotebookMembers(10));

    await waitFor(() => {
      expect(result.current.members).toHaveLength(2);
    });

    await act(async () => {
      await result.current.inviteMember({ email: "user@example.com", role: "editor" });
    });

    expect(result.current.members).toEqual([
      buildMember({ user_id: 1, email: "owner@example.com", role: "owner" }),
      buildMember({ user_id: 2, email: "user@example.com", role: "editor", name: "Updated User" }),
    ]);
  });

  it("restores previous role when update request fails", async () => {
    mockedListNotebookMembersRequest.mockResolvedValueOnce([
      buildMember({ user_id: 1, email: "owner@example.com", role: "owner" }),
      buildMember({ user_id: 2, email: "viewer@example.com", role: "viewer" }),
    ]);
    mockedUpdateNotebookMemberRoleRequest.mockRejectedValueOnce(new Error("Role update failed"));

    const { result } = renderHook(() => useNotebookMembers(10));

    await waitFor(() => {
      expect(result.current.members.map((member) => member.role)).toEqual(["owner", "viewer"]);
    });

    await act(async () => {
      await result.current.updateRole(2, "editor");
    });

    expect(result.current.members.map((member) => member.role)).toEqual(["owner", "viewer"]);
    expect(result.current.error).toBe("Role update failed");
  });

  it("returns empty state when notebook is not selected", async () => {
    const { result } = renderHook(() => useNotebookMembers(null));

    await waitFor(() => {
      expect(result.current.members).toEqual([]);
    });

    expect(mockedListNotebookMembersRequest).not.toHaveBeenCalled();
  });
});
