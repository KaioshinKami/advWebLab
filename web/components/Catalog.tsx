"use client";
import { useRef, useState } from "react";
import type { Course } from "@/lib/types";
import CourseCard from "./CourseCard";
const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
export default function Catalog({
  initial,
  initialTotal,
  favorites,
  canFavorite,
}: {
  initial: Course[];
  initialTotal: number;
  favorites: string[];
  canFavorite: boolean;
}) {
  const [courses, setCourses] = useState(initial),
    [total, setTotal] = useState(initialTotal),
    [page, setPage] = useState(1),
    [pending, setPending] = useState(false),
    [error, setError] = useState("");
  const filters = useRef<HTMLFormElement>(null);
  async function load(nextPage: number) {
    setPending(true);
    setError("");
    const data = new FormData(filters.current!);
    const query = new URLSearchParams({
      page: String(nextPage),
      page_size: "6",
      sort: String(data.get("sort")),
    });
    for (const key of ["level", "is_elective", "q"]) {
      const value = String(data.get(key) ?? "");
      if (value) query.set(key, value);
    }
    try {
      const response = await fetch(`${API}/courses?${query}`, {
        cache: "no-store",
      });
      if (!response.ok) throw new Error("Не удалось загрузить каталог");
      setCourses(await response.json());
      setTotal(Number(response.headers.get("X-Total-Count")));
      setPage(nextPage);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPending(false);
    }
  }
  return (
    <>
      <form
        ref={filters}
        onSubmit={(e) => {
          e.preventDefault();
          void load(1);
        }}
        className="panel mb-7 grid gap-4 sm:grid-cols-2 lg:grid-cols-5"
      >
        <label>
          По названию
          <input className="field" name="q" maxLength={200} />
        </label>
        <label>
          Уровень
          <select className="field" name="level">
            <option value="">Все уровни</option>
            <option>beginner</option>
            <option>intermediate</option>
            <option>advanced</option>
          </select>
        </label>
        <label>
          Тип
          <select className="field" name="is_elective">
            <option value="">Все курсы</option>
            <option value="true">Факультативные</option>
            <option value="false">Основные</option>
          </select>
        </label>
        <label>
          Сортировка
          <select className="field" name="sort">
            <option value="popular">Популярные</option>
            <option value="title">По названию</option>
          </select>
        </label>
        <button className="button self-end" disabled={pending}>
          {pending ? "Загрузка…" : "Применить"}
        </button>
        <button
          type="button"
          className="button secondary self-end"
          disabled={pending}
          onClick={() => {
            filters.current?.reset();
            void load(1);
          }}
        >
          Сбросить
        </button>
      </form>
      {error && (
        <p role="alert" className="bad mb-5">
          {error}{" "}
          <button className="link" onClick={() => load(page)}>
            Повторить
          </button>
        </p>
      )}
      <p role="status" className="muted mb-4">
        Найдено курсов: {total}
      </p>
      {courses.length ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {courses.map((c) => (
            <CourseCard
              key={c.id}
              {...c}
              favorite={favorites.includes(c.id)}
              canFavorite={canFavorite}
            />
          ))}
        </div>
      ) : (
        <p className="panel">
          Курсы не найдены. Измените фильтры и попробуйте снова.
        </p>
      )}
      <div className="mt-7 flex flex-wrap items-center gap-4">
        <button
          className="button secondary"
          disabled={pending || page <= 1}
          onClick={() => load(page - 1)}
        >
          ← Назад
        </button>
        <span>
          Страница {page} из {Math.max(1, Math.ceil(total / 6))}
        </span>
        <button
          className="button secondary"
          disabled={pending || page * 6 >= total}
          onClick={() => load(page + 1)}
        >
          Далее →
        </button>
      </div>
    </>
  );
}
