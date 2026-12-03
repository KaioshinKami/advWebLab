"use client";
export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <section className="panel">
      <h1>Не удалось загрузить данные</h1>
      <p role="alert" className="muted mt-4">
        Сервис временно недоступен. Попробуйте ещё раз через несколько секунд.
      </p>
      <button className="button mt-6" onClick={reset}>
        Повторить
      </button>
    </section>
  );
}
