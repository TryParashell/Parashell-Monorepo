const NULL_BODY_STATUSES = new Set([101, 204, 205, 304]);

export function statusAllowsBody(status: number): boolean {
  return !NULL_BODY_STATUSES.has(status);
}

export function resolveStreamingStatus(status: number | undefined): number {
  if (typeof status !== "number" || !Number.isFinite(status)) {
    return 200;
  }
  return statusAllowsBody(status) ? status : 200;
}
