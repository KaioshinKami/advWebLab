import Link from "next/link";
import type { Course } from "@/lib/types";
import { duration } from "@/lib/types";
import FavoriteButton from "./FavoriteButton";
export default function CourseCard({
  favorite = false,
  canFavorite = false,
  ...course
}: Course & { favorite?: boolean; canFavorite?: boolean }) {
  return (
    <article className="panel flex min-w-0 flex-col">
      <div className="mb-4 flex flex-wrap gap-2">
        <span className="pill">{course.level}</span>
        {course.isElective && <span className="pill">Факультатив</span>}
      </div>
      <Link href={`/courses/${course.id}`} className="group">
        <h2 className="group-hover:underline">{course.title}</h2>
        <p className="muted mt-3 line-clamp-3 text-sm leading-relaxed">
          {course.description}
        </p>
      </Link>
      <p className="muted mt-5 text-sm">
        {course.lessonsCount} уроков · {duration(course.durationSeconds)} ·{" "}
        {course.credits} кредитов
      </p>
      <p className="muted mt-2 text-sm">
        ♥ {course.likes} · {course.enrolledCount} записей · ★{" "}
        {course.averageRating?.toFixed(1) ?? "—"} ({course.reviewsCount})
      </p>
      <div className="mt-auto flex flex-wrap gap-3 pt-6">
        <Link href={`/courses/${course.id}`} className="button secondary">
          Открыть курс
        </Link>
        {canFavorite && (
          <FavoriteButton courseId={course.id} initial={favorite} />
        )}
      </div>
    </article>
  );
}
