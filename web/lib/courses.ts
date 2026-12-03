import { api, APIError } from "@/lib/dal";
import type { Course } from "@/lib/types";
export type { Course, Enrollment } from "@/lib/types";
export async function getCourses(): Promise<Course[]> {
  return api<Course[]>("/courses");
}
export async function getCourse(id: string): Promise<Course | undefined> {
  try {
    return await api<Course>(`/courses/${encodeURIComponent(id)}`);
  } catch (error) {
    if (error instanceof APIError && error.status === 404) return undefined;
    throw error;
  }
}
