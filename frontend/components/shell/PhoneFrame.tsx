import type { ReactNode } from "react";

const styles = {
  stage: "flex min-h-dvh w-full items-center justify-center bg-stage",
  frame:
    "phone-container phone-frame relative h-dvh w-full overflow-hidden bg-bg",
} as const;

type PhoneFrameProps = {
  children: ReactNode;
};

export function PhoneFrame({ children }: PhoneFrameProps) {
  return (
    <div className={styles.stage}>
      <div className={styles.frame}>{children}</div>
    </div>
  );
}
