"use client";
import { useEffect, useState } from "react";
import { request } from "@/lib/client";
import type { Course } from "@/lib/types";
const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const WS = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws";
export default function LiveCounters({
  course,
  enabled,
}: {
  course: Course;
  enabled: boolean;
}) {
  const [counts, setCounts] = useState({
      likes: course.likes,
      enrolled: course.enrolledCount,
    }),
    [online, setOnline] = useState(false);
  useEffect(() => {
    let stopped = false,
      socket: WebSocket | undefined,
      timer: ReturnType<typeof setTimeout>,
      heartbeat: ReturnType<typeof setInterval>,
      delay = 1000;
    async function refresh() {
      try {
        const r = await fetch(`${API}/courses/${course.id}`, {
          cache: "no-store",
        });
        if (r.ok) {
          const value: Course = await r.json();
          if (!stopped)
            setCounts({ likes: value.likes, enrolled: value.enrolledCount });
        }
      } catch {
        /* Reconnect will refresh again. */
      }
    }
    async function connect() {
      try {
        const result = await request<{ ticket: string }>("ws/ticket", "POST");
        if (stopped) return;
        socket = new WebSocket(
          `${WS}?ticket=${encodeURIComponent(result.ticket)}`,
        );
        socket.onopen = () => {
          setOnline(true);
          delay = 1000;
          void refresh();
          heartbeat = setInterval(() => {
            if (socket?.readyState === WebSocket.OPEN)
              socket.send(JSON.stringify({ type: "ping" }));
          }, 20000);
        };
        socket.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data) as {
              type: string;
              courseId?: string;
              likes?: number;
              enrolled?: number;
            };
            if (data.courseId !== course.id) return;
            if (data.type === "course.liked" && typeof data.likes === "number")
              setCounts((c) => ({ ...c, likes: data.likes! }));
            else if (
              (data.type === "enrollment.created" ||
                data.type === "enrollment.deleted") &&
              typeof data.enrolled === "number"
            )
              setCounts((c) => ({ ...c, enrolled: data.enrolled! }));
            else void refresh();
          } catch {
            /* Ignore malformed frames. */
          }
        };
        socket.onclose = () => {
          clearInterval(heartbeat);
          setOnline(false);
          if (!stopped) {
            timer = setTimeout(connect, delay);
            delay = Math.min(delay * 2, 30000);
          }
        };
      } catch {
        if (!stopped) {
          timer = setTimeout(connect, delay);
          delay = Math.min(delay * 2, 30000);
        }
      }
    }
    const updated = () => {
      void refresh();
    };
    window.addEventListener("catalog-update", updated);
    if (enabled) void connect();
    return () => {
      stopped = true;
      clearTimeout(timer);
      clearInterval(heartbeat);
      socket?.close();
      window.removeEventListener("catalog-update", updated);
    };
  }, [course.id, enabled]);
  return (
    <div className="mt-6 flex flex-wrap gap-3" aria-live="polite">
      <span className="pill">♥ {counts.likes} лайков</span>
      <span className="pill">{counts.enrolled} записей</span>
      {enabled && (
        <span className="pill">
          {online ? "● Онлайн" : "○ Переподключение…"}
        </span>
      )}
    </div>
  );
}
