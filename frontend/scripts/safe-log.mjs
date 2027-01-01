export function safeLog(line) {
  return line.replace(/(https?:\/\/[^\s?#]+)\?[^\s]*/g, "$1?[redacted]");
}
