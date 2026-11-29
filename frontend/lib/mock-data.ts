import type { ChatMessage } from "@/lib/chat";
import { UI } from "@/lib/strings";
import type { AgentKind, JobCardPayload } from "@/lib/types";

export const greetings: Record<AgentKind, string> = UI.greetings;

export const scribeJobCard: JobCardPayload = {
  vehicle_number: "UP32AB1234",
  vehicle_model: "Honda Activa 6G",
  symptom: "Start nahi ho rahi, kick par bhi nahi chalti.",
  diagnosis: "Spark plug kaala, air filter jam.",
  labour_charge: 250,
  total_amount: 520,
  actions: [
    { type: "change", description: "Spark Plug" },
    { type: "clean", description: "Air Filter" },
  ],
  parts: [
    { name: "Spark Plug", quantity: 1, unit: "pcs", price: 180 },
    { name: "Air Filter", quantity: 1, unit: "pcs", price: 90 },
  ],
};

export const scribeSeed: ChatMessage[] = [
  {
    id: "scribe-greeting",
    role: "agent",
    lang: "hi-IN",
    text: greetings.scribe,
  },
  {
    id: "scribe-user",
    role: "user",
    lang: "hi-IN",
    text: "Bhai, Activa start nahi ho rahi. Kick maar raha hoon, phir bhi nahi.",
  },
  {
    id: "scribe-ack",
    role: "agent",
    lang: "hi-IN",
    text: "समझ गया। स्पार्क प्लग और एयर फिल्टर चेक करता हूँ।",
  },
  {
    id: "scribe-card",
    role: "agent",
    lang: "hi-IN",
    text: "सही है?",
    jobCard: scribeJobCard,
    cardStatus: "open",
  },
];

export const cannedUserLine: Record<AgentKind, string> = {
  scribe: "Haan bhai, aage batao.",
  mentor: "Theek hai, aur kya check karun?",
};
