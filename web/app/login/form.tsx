"use client";
import Link from "next/link";
import { useActionState } from "react";
import { authenticate } from "./actions";
import { Button } from "@/components/ui/button";
export default function AuthForm({
  register = false,
  next = "/my-courses",
  expired = false,
}: {
  register?: boolean;
  next?: string;
  expired?: boolean;
}) {
  const [state, action, pending] = useActionState(authenticate, {});
  return (
    <section className="panel mx-auto max-w-md">
      <p className="eyebrow">Course Compass</p>
      <h1>{register ? "Создать аккаунт" : "Вход"}</h1>
      {expired && (
        <p role="status" className="muted">
          Сессия истекла. Войдите, чтобы продолжить.
        </p>
      )}
      <form action={action} className="form-grid mt-6">
        <input type="hidden" name="next" value={next} />
        <input type="hidden" name="register" value={String(register)} />
        {register && (
          <label>
            Имя
            <input
              className="field"
              name="name"
              autoComplete="name"
              minLength={2}
              maxLength={120}
              required
              defaultValue={state.name}
            />
            {state.fields?.name && (
              <span className="bad">{state.fields.name}</span>
            )}
          </label>
        )}
        <label>
          E-mail
          <input
            className="field"
            type="email"
            name="email"
            autoComplete="username"
            required
            defaultValue={state.email}
          />
          {state.fields?.email && (
            <span className="bad">{state.fields.email}</span>
          )}
        </label>
        <label>
          Пароль
          <input
            className="field"
            type="password"
            name="password"
            autoComplete={register ? "new-password" : "current-password"}
            minLength={register ? 15 : 1}
            maxLength={128}
            required
          />
          {register && (
            <span className="muted text-sm">
              От 15 до 128 символов. Любые символы разрешены.
            </span>
          )}
          {state.fields?.password && (
            <span className="bad">{state.fields.password}</span>
          )}
        </label>
        {state.error && (
          <p role="alert" className="bad">
            {state.error}
          </p>
        )}
        <Button
          type="submit"
          size="lg"
          variant="course"
          disabled={pending}
          className="h-11"
        >
          {pending ? "Подождите…" : register ? "Зарегистрироваться" : "Войти"}
        </Button>
      </form>
      <p className="mt-5">
        <Link
          className="link"
          href={`${register ? "/login" : "/register"}?next=${encodeURIComponent(next)}`}
        >
          {register
            ? "Уже есть аккаунт? Войти"
            : "Нет аккаунта? Зарегистрироваться"}
        </Link>
      </p>
    </section>
  );
}
