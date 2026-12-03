import Link from "next/link";
export default function Home() {
  return (
    <section className="py-12">
      <p className="eyebrow">Открывайте новые возможности</p>
      <h1 className="max-w-4xl text-5xl font-bold tracking-tight sm:text-7xl">
        Знания, которые превращаются в навыки.
      </h1>
      <p className="muted mt-7 max-w-2xl text-xl">
        Выберите курс, смотрите видеоуроки и сохраняйте свой прогресс. Умный
        помощник подскажет, с чего начать.
      </p>
      <div className="mt-9 flex flex-wrap gap-3">
        <Link className="button" href="/courses">
          Открыть каталог →
        </Link>
        <Link className="button secondary" href="/assistant">
          Подобрать курс с AI
        </Link>
      </div>
      <div className="mt-16 grid gap-4 sm:grid-cols-3">
        {[
          [
            "01",
            "Учитесь по шагам",
            "Короткие видеоуроки, превью и удобная перемотка.",
          ],
          [
            "02",
            "Видите результат",
            "Личный прогресс и продолжение с нужного урока.",
          ],
          [
            "03",
            "Находите своё",
            "Поиск по смыслу, рекомендации и похожие курсы.",
          ],
        ].map(([n, t, d]) => (
          <article key={n} className="panel">
            <p className="eyebrow">{n}</p>
            <h2>{t}</h2>
            <p className="muted mt-3">{d}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
