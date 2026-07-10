export type ChatSession = {
  id: string;
  name: string;
  icon: string;
  starred: boolean;
  archived: boolean;
  createdAt: number;
  updatedAt: number;
};

export type ChatSessionInput = {
  id: string;
  name: string;
  icon: string;
  starred?: boolean;
  archived?: boolean;
};

export type ChatSessionPatch = {
  name?: string;
  icon?: string;
  starred?: boolean;
  archived?: boolean;
};
