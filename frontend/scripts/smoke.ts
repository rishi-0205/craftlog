import WebSocket, { type RawData } from "ws";
import { CONFIG } from "../lib/config";
import {
  agentSelect,
  parseServerMessage,
  textInput,
  type AgentKind,
  type ServerMessage,
} from "../lib/types";

const DEFAULT_TEXT: Record<AgentKind, string> = {
  scribe:
    "Honda Activa UP32AB1234, start nahi ho rahi thi, spark plug badla 180 rupaye, air filter saaf kiya, labour 250",
  mentor: "Activa start nahi ho rahi, battery theek hai",
};

function out(line: string): void {
  process.stdout.write(`${line}\n`);
}

function parseArgs(argv: string[]): {
  agent: AgentKind;
  text: string;
  wsUrl: string;
} {
  let agent: AgentKind = "scribe";
  let text: string | undefined;
  let wsUrl: string = CONFIG.WS_URL;

  for (const arg of argv) {
    if (arg === "--mentor") agent = "mentor";
    else if (arg.startsWith("--text=")) text = arg.slice("--text=".length);
    else if (arg.startsWith("--url=")) wsUrl = arg.slice("--url=".length);
  }

  return {
    agent,
    text: text ?? DEFAULT_TEXT[agent],
    wsUrl: wsUrl.replace(/\/+$/, ""),
  };
}

function toHttpBase(wsUrl: string): string {
  if (wsUrl.startsWith("wss://")) return `https://${wsUrl.slice(6)}`;
  if (wsUrl.startsWith("ws://")) return `http://${wsUrl.slice(5)}`;
  return wsUrl;
}

function rawToString(data: RawData): string {
  if (typeof data === "string") return data;
  if (Array.isArray(data)) return Buffer.concat(data).toString("utf8");
  if (data instanceof ArrayBuffer) return Buffer.from(data).toString("utf8");
  return data.toString("utf8");
}

function previewText(msg: ServerMessage): string {
  if (msg.type === "agent_text" || msg.type === "transcript") {
    return msg.payload.text.slice(0, 80);
  }
  if (msg.type === "error") return msg.payload.message.slice(0, 80);
  if (msg.type === "saved") return msg.payload.job_id.slice(0, 80);
  return "";
}

async function checkHealth(httpBase: string): Promise<void> {
  try {
    const res = await fetch(`${httpBase}/health`, {
      signal: AbortSignal.timeout(5000),
    });
    if (!res.ok) {
      out(`health: FAIL HTTP ${res.status}`);
      out("Is the backend running on this URL?");
      process.exit(1);
    }
    out("health: ok");
  } catch (err) {
    const reason = err instanceof Error ? err.message : String(err);
    out(`health: FAIL ${reason}`);
    out("Is the backend running on this URL?");
    process.exit(1);
  }
}

async function main(): Promise<void> {
  const { agent, text, wsUrl } = parseArgs(process.argv.slice(2));
  out(`url: ${wsUrl}`);
  await checkHealth(toHttpBase(wsUrl));

  const sessionId = crypto.randomUUID();
  const ws = new WebSocket(`${wsUrl}/ws/${sessionId}`);
  const connectTime = Date.now();
  let turnSendTime = 0;
  let greeted = false;
  let sawJobCard = false;
  let jobCardKeys: string[] = [];
  let parseFailed = false;
  let sawError = false;
  let timedOut = false;
  let finished = false;
  let turnTimer: ReturnType<typeof setTimeout> | undefined;

  const finish = (): void => {
    if (finished) return;
    finished = true;
    if (turnTimer) clearTimeout(turnTimer);
    if (agent === "scribe") {
      out(`job_card arrived: ${sawJobCard ? "yes" : "no"}`);
      if (sawJobCard) out(`job_card keys: ${jobCardKeys.join(", ")}`);
    }
    if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
      ws.close();
    }
    process.exitCode = !parseFailed && !sawError && !timedOut ? 0 : 1;
  };

  ws.on("open", () => {
    ws.send(agentSelect(sessionId, agent));
  });

  ws.on("message", (data: RawData) => {
    const elapsed = Date.now() - connectTime;
    const raw = rawToString(data);
    const msg = parseServerMessage(raw);
    if (msg === null) {
      parseFailed = true;
      out(`[${elapsed}ms] PARSE FAIL ${raw}`);
      return;
    }

    const preview = previewText(msg);
    out(`[${elapsed}ms] ${msg.type}${preview ? `: ${preview}` : ""}`);

    if (!greeted && msg.type === "agent_text") {
      greeted = true;
      out(`greeting latency: ${elapsed} ms`);
      turnSendTime = Date.now();
      ws.send(textInput(sessionId, text));
      turnTimer = setTimeout(() => {
        timedOut = true;
        out("TIMEOUT");
        finish();
      }, 120_000);
      return;
    }

    if (!greeted) return;

    if (msg.type === "job_card") {
      sawJobCard = true;
      jobCardKeys = Object.keys(msg.payload);
    } else if (msg.type === "agent_text") {
      out(`turn latency: ${Date.now() - turnSendTime} ms`);
      finish();
    } else if (msg.type === "error") {
      sawError = true;
      finish();
    }
  });

  ws.on("error", (err: Error) => {
    sawError = true;
    out(`ws error: ${err.message}`);
    finish();
  });

  ws.on("close", () => {
    if (!finished) finish();
  });
}

void main();
