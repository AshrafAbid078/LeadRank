import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";
import { safeLog } from "./safe-log.mjs";
const next = fileURLToPath(
  new URL("../node_modules/next/dist/bin/next", import.meta.url),
);
const child = spawn(
  process.execPath,
  [next, "start", ...process.argv.slice(2)],
  { stdio: ["inherit", "pipe", "pipe"], windowsHide: true },
);
for (const [stream, target] of [
  [child.stdout, process.stdout],
  [child.stderr, process.stderr],
]) {
  const lines = createInterface({ input: stream });
  lines.on("line", (line) => target.write(safeLog(line) + "\n"));
}
child.on("error", () => {
  process.stderr.write("Frontend process failed to start.\n");
  process.exitCode = 1;
});
child.on("exit", (code) => process.exit(code ?? 1));
for (const signal of ["SIGTERM", "SIGINT"])
  process.on(signal, () => child.kill(signal));
