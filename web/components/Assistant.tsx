"use client";
import Link from "next/link";
import { useState } from "react";
import { request, RequestError } from "@/lib/client";
import FieldError from "@/components/FieldError";
type Hit = { courseId: string; title: string; score: number };
type AIInfo = {
  mode: "mock" | "live";
  provider: "mock" | "openai" | "anthropic";
  model: string;
};
function modeLabel(info: AIInfo) {
  if (info.mode === "mock") return "Демонстрационный (mock)";
  return `${info.provider === "anthropic" ? "Claude" : "OpenAI"} (live) · ${info.model}`;
}
export default function Assistant() {
  const [pending, setPending] = useState(""),
    [error, setError] = useState(""),
    [hits, setHits] = useState<Hit[] | null>(null),
    [recommendations, setRecommendations] = useState<
      { courseId: string; reason: string }[] | null
    >(null),
    [answer, setAnswer] = useState<
      (AIInfo & { answer: string; sources: Hit[] }) | null
    >(null),
    [recommendationInfo, setRecommendationInfo] = useState<AIInfo | null>(null);
  const [problem, setProblem] = useState<{
    kind: string;
    error: RequestError;
  } | null>(null);
  async function run(kind: string, form: FormData) {
    setPending(kind);
    setError("");
    setProblem(null);
    const value = String(form.get("text"));
    try {
      if (kind === "search")
        setHits(
          await request<Hit[]>(`search?q=${encodeURIComponent(value)}&limit=5`),
        );
      if (kind === "recommend") {
        const result = await request<
          AIInfo & {
            recommendations: { courseId: string; reason: string }[];
          }
        >("ai/recommend", "POST", { interests: value });
        setRecommendations(result.recommendations);
        setRecommendationInfo(result);
      }
      if (kind === "ask")
        setAnswer(await request("ai/ask", "POST", { question: value }));
    } catch (e) {
      setError((e as Error).message);
      if (e instanceof RequestError) setProblem({ kind, error: e });
    } finally {
      setPending("");
    }
  }
  return (
    <div className="mt-8 grid gap-6">
      {[
        ["search", "Поиск по смыслу", "Например: защита аккаунтов"],
        ["recommend", "Подобрать курсы", "Какие навыки хотите освоить?"],
        [
          "ask",
          "Вопрос по каталогу",
          "Какие курсы помогают изучить базы данных?",
        ],
      ].map(([kind, title, placeholder]) => (
        <section className="panel" key={kind}>
          <h2>{title}</h2>
          <form
            action={(form) => run(kind, form)}
            className="mt-4 flex flex-wrap items-end gap-3"
          >
            <label className="min-w-0 flex-1">
              {kind === "search"
                ? "Запрос"
                : kind === "recommend"
                  ? "Ваши интересы"
                  : "Вопрос"}
              <input
                className="field"
                name="text"
                minLength={kind === "search" ? 2 : 3}
                maxLength={kind === "search" ? 200 : 500}
                placeholder={placeholder}
                required
              />
              <FieldError
                problem={problem?.kind === kind ? problem.error : null}
                field={
                  kind === "search"
                    ? "q"
                    : kind === "recommend"
                      ? "interests"
                      : "question"
                }
              />
            </label>
            <button className="button" disabled={!!pending}>
              {pending === kind
                ? "Подождите…"
                : kind === "search"
                  ? "Найти"
                  : kind === "recommend"
                    ? "Подобрать"
                    : "Спросить"}
            </button>
          </form>
          {kind === "search" && hits && (
            <div className="mt-5">
              {hits.length ? (
                hits.map((h) => (
                  <p key={h.courseId} className="mt-3">
                    <Link className="link" href={`/courses/${h.courseId}`}>
                      {h.title}
                    </Link>{" "}
                    <span className="muted">· {h.score.toFixed(2)}</span>
                  </p>
                ))
              ) : (
                <p>Подходящих курсов нет. Попробуйте другой запрос.</p>
              )}
            </div>
          )}
          {kind === "recommend" && recommendations && (
            <div className="mt-5">
              {recommendationInfo && (
                <p className="muted text-sm">
                  Режим: {modeLabel(recommendationInfo)}
                </p>
              )}
              {recommendations.length ? (
                recommendations.map((r) => (
                  <article key={r.courseId} className="mt-4">
                    <Link className="link" href={`/courses/${r.courseId}`}>
                      {r.courseId}
                    </Link>
                    <p className="mt-1">{r.reason}</p>
                  </article>
                ))
              ) : (
                <p>Вы уже записаны на все доступные курсы.</p>
              )}
            </div>
          )}
          {kind === "ask" && answer && (
            <div className="mt-5">
              <p className="muted text-sm">Режим: {modeLabel(answer)}</p>
              <p className="mt-3 whitespace-pre-wrap">{answer.answer}</p>
              {answer.sources.length > 0 && (
                <>
                  <h3 className="mt-4 font-semibold">Источники</h3>
                  {answer.sources.map((h) => (
                    <p key={h.courseId} className="mt-2">
                      <Link className="link" href={`/courses/${h.courseId}`}>
                        {h.title}
                      </Link>
                    </p>
                  ))}
                </>
              )}
            </div>
          )}
        </section>
      ))}
      {error && (
        <p role="alert" className="panel bad">
          {error}
        </p>
      )}
    </div>
  );
}
