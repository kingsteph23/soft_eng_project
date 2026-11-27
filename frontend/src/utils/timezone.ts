/** The browser's IANA timezone, e.g. "America/New_York". Sent at registration. */
export function browserTimezone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone;
}
