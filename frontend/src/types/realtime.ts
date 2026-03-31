export type CellEventType = "create_cell" | "update_cell" | "delete_cell" | "reorder_cells";

export interface NotebookCellEventClientMessage {
  type: "cell_event";
  event: CellEventType;
  payload: Record<string, unknown>;
}

export interface NotebookCellEventServerMessage {
  type: "cell_event";
  notebook_id: number;
  event: CellEventType;
  payload: Record<string, unknown>;
  source_client_id: string;
  server_ts: string;
}

export interface NotebookJoinAckMessage {
  type: "join_ack";
  notebook_id: number;
  client_id: string;
  server_ts: string;
}

export interface NotebookRealtimeErrorMessage {
  type: "error";
  detail: string;
}

export type NotebookRealtimeServerMessage =
  | NotebookCellEventServerMessage
  | NotebookJoinAckMessage
  | NotebookRealtimeErrorMessage;
