import { verifySession } from "@/lib/dal";
import Assistant from "@/components/Assistant";
export default async function Page() {
  await verifySession("/assistant");
  return (
    <section>
      <p className="eyebrow">AI-помощник</p>
      <h1>Найдите свою траекторию.</h1>
      <p className="muted mt-4">
        Рекомендации, поиск по смыслу и ответы с источниками из каталога.
      </p>
      <Assistant />
    </section>
  );
}
