import { Card } from "@/components/ui/Card";
import { CONFIG } from "@/lib/config";
import { formatInr } from "@/lib/format";
import { UI } from "@/lib/strings";
import type { JobCardPayload } from "@/lib/types";

const styles = {
  card: "flex w-card-w max-w-full flex-col gap-3",
  title: "type-card-title text-fg",
  vehicleRow: "flex items-center justify-between gap-2",
  vehicleNumber: "type-vehicle-no break-words",
  brand: "flex shrink-0 flex-col items-end text-right",
  brandName: "type-vehicle-brand text-muted",
  vehicleName: "type-vehicle-name",
  section: "flex flex-col gap-1",
  label: "type-problems-label text-muted",
  list: "flex flex-col",
  row: "flex min-h-8 items-center gap-1.5 border-b border-line py-1.5 last:border-b-0",
  dot: "h-1 w-1 shrink-0 rounded-pill bg-primary",
  text: "type-problem flex-1 break-words",
  bill: "flex flex-col gap-1.5 border-t border-line pt-2",
  partRow: "flex items-baseline justify-between gap-2",
  partName: "type-chat break-words",
  partMeta: "type-problems-label text-muted",
  total:
    "mt-1 flex items-center justify-between gap-2 rounded-btn bg-gradient-brand px-2 py-1.5 text-on-primary",
  totalLabel: "type-btn",
  totalValue: "type-vehicle-name",
} as const;

function splitModel(model: string | null | undefined) {
  if (!model) {
    return { brand: null, name: UI.dash };
  }

  const [first, ...rest] = model.split(" ");

  return rest.length > 0
    ? { brand: first, name: rest.join(" ") }
    : { brand: null, name: first };
}

type JobCardProps = {
  jobCard: JobCardPayload;
};

export function JobCard({ jobCard }: JobCardProps) {
  const { brand, name } = splitModel(jobCard.vehicle_model);
  const problems = [
    jobCard.symptom,
    jobCard.diagnosis,
    ...(CONFIG.SHOW_WORK_AND_BILL
      ? jobCard.actions.map((action) => `${action.type} ${action.description}`)
      : []),
  ].filter((problem): problem is string => Boolean(problem));

  return (
    <Card className={styles.card}>
      <h3 className={styles.title}>{UI.jobCardTitle}</h3>

      <div className={styles.vehicleRow}>
        <span className={styles.vehicleNumber}>
          {jobCard.vehicle_number ?? UI.dash}
        </span>
        <span className={styles.brand}>
          {brand ? <span className={styles.brandName}>{brand}</span> : null}
          <span className={styles.vehicleName}>{name}</span>
        </span>
      </div>

      {problems.length > 0 ? (
        <div className={styles.section}>
          <span className={styles.label}>{UI.labels.problems}</span>
          <div className={styles.list}>
            {problems.map((problem, index) => (
              <div key={`${problem}-${index}`} className={styles.row}>
                <span aria-hidden="true" className={styles.dot} />
                <span className={styles.text}>{problem}</span>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {CONFIG.SHOW_WORK_AND_BILL ? (
        <div className={styles.bill}>
          <span className={styles.label}>{UI.labels.parts}</span>
          {jobCard.parts.map((part, index) => (
            <div key={`${part.name}-${index}`} className={styles.partRow}>
              <span className={styles.partName}>
                {part.name}{" "}
                <span className={styles.partMeta}>
                  {part.quantity} {part.unit}
                </span>
              </span>
              <span className={styles.partName}>{formatInr(part.price)}</span>
            </div>
          ))}
          <div className={styles.partRow}>
            <span className={styles.label}>{UI.labels.labour}</span>
            <span className={styles.partName}>
              {formatInr(jobCard.labour_charge)}
            </span>
          </div>
          <div className={styles.total}>
            <span className={styles.totalLabel}>{UI.labels.total}</span>
            <span className={styles.totalValue}>
              {jobCard.total_amount == null
                ? UI.pending
                : formatInr(jobCard.total_amount)}
            </span>
          </div>
        </div>
      ) : null}
    </Card>
  );
}
