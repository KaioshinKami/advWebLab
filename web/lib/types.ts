export type User = {
  id: number;
  email: string;
  role: "student" | "admin";
  studentId: number | null;
};
export type Course = {
  id: string;
  title: string;
  description: string;
  level: string;
  credits: number;
  isElective: boolean;
  likes: number;
  enrolledCount: number;
  lessonsCount: number;
  durationSeconds: number;
  averageRating: number | null;
  reviewsCount: number;
};
export type Lesson = {
  id: number;
  title: string;
  position: number;
  durationSeconds: number;
  isPreview: boolean;
  courseId?: string;
  description?: string;
  hasVideo?: boolean;
  videoType?: string | null;
  videoSize?: number | null;
};
export type Progress = {
  completedLessonIds: number[];
  completedLessons: number;
  totalLessons: number;
  percent: number;
  nextLessonId: number | null;
};
export type Enrollment = {
  id: number;
  courseId: string;
  studentId: number;
  enrolledAt: string;
};
export type Review = {
  id: number;
  rating: number;
  comment: string;
  hidden: boolean;
  createdAt: string;
};
export type Problem = {
  detail?: string;
  errors?: { field: string; message: string }[];
};
export const duration = (seconds: number) =>
  `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
