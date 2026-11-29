export type MentorReplyData = {
  summary: string;
  caseCount: string | null;
  steps: string[];
  parts: string[];
};

const STEPS_HEADER = "यह करो:";
const PARTS_PREFIX = "ज़रूरी पार्ट्स:";
const CASE_MARKER = "पिछले मामलों";

export function parseMentorReply(text: string): MentorReplyData | null {
  const lines = text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);

  if (lines.length === 0) {
    return null;
  }

  const stepsIndex = lines.findIndex((line) => line.startsWith(STEPS_HEADER));
  if (stepsIndex === -1) {
    return null;
  }

  const steps = lines
    .slice(stepsIndex + 1)
    .filter((line) => /^\d+\.\s/.test(line))
    .map((line) => line.replace(/^\d+\.\s+/, "").trim())
    .filter(Boolean);

  if (steps.length === 0) {
    return null;
  }

  const caseLine = lines.find(
    (line) => line.startsWith("(") && line.includes(CASE_MARKER),
  );
  const caseCount = caseLine
    ? caseLine.replace(/^\(/, "").replace(/\)$/, "").trim()
    : null;

  const partsLine = lines.find((line) => line.startsWith(PARTS_PREFIX));
  const parts = partsLine
    ? partsLine
        .slice(PARTS_PREFIX.length)
        .trim()
        .replace(/।$/, "")
        .split(",")
        .map((part) => part.trim())
        .filter(Boolean)
    : [];

  return {
    summary: lines[0],
    caseCount,
    steps,
    parts,
  };
}
