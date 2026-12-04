import type { RequestError } from "@/lib/client";
export default function FieldError({
  problem,
  field,
}: {
  problem: RequestError | null;
  field: string;
}) {
  const text = problem?.fields[field];
  return text ? (
    <span role="alert" className="bad block text-sm">
      {text}
    </span>
  ) : null;
}
