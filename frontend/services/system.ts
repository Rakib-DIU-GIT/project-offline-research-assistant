import { request } from "./api";
import type { SystemStatus } from "@/types/api";

export const systemApi = {
  status: () => request<SystemStatus>("/api/system/status"),
};
