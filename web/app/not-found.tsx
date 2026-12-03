import Link from "next/link";
export default function NotFound() {
  return (
    <section className="panel">
      <h1>Страница не найдена</h1>
      <p className="muted mt-4">Возможно, курс или урок был удалён.</p>
      <Link className="button mt-6" href="/courses">
        Вернуться в каталог
      </Link>
    </section>
  );
}
