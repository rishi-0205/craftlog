import { agentMessage } from "@/lib/chat";
import type { ChatMessage } from "@/lib/chat";
import { scribeJobCard } from "@/lib/mock-data";
import type { AgentKind } from "@/lib/types";

const MENTOR_REPLY =
  "लगता है स्पार्क प्लग ख़राब है। 4 पिछले मामलों में यही मिला था।\n" +
  "यह करो:\n" +
  "1. स्पार्क प्लग निकालकर जांचो।\n" +
  "2. ज़रूरत हो तो नया लगाओ।\n" +
  "3. एयर फ़िल्टर साफ़ करो।\n" +
  "ज़रूरी पार्ट्स: स्पार्क प्लग, एयर फ़िल्टर।";

const SCRIBE_ASK = "गाड़ी का नंबर और मॉडल बताओ।";
const SCRIBE_CHECK = "सही है?";
const SCRIBE_NEXT = "ठीक है, बताओ क्या बदलना है?";

export function getMockReply(agent: AgentKind, turn: number): ChatMessage[] {
  if (agent === "mentor") {
    return [agentMessage(MENTOR_REPLY)];
  }

  if (turn <= 1) {
    return [agentMessage(SCRIBE_ASK)];
  }

  if (turn === 2) {
    return [agentMessage(SCRIBE_CHECK, scribeJobCard)];
  }

  return [agentMessage(SCRIBE_NEXT)];
}
