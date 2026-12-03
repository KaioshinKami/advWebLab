export function safeNext(value: unknown): string {
  if (
    typeof value !== "string" ||
    !value.startsWith("/") ||
    value.startsWith("//") ||
    /[\\\x00-\x20]/.test(value) ||
    /%2f|%5c|%0[ad]/i.test(value)
  )
    return "/my-courses";
  if (value.startsWith("/login") || value.startsWith("/register"))
    return "/my-courses";
  return value;
}
