import { Brand } from "@/components/brand";
import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { StudioStoryboard } from "@/components/studio-storyboard";

/** An inset studio board and a focused form share the public site's visual language. */
export async function AuthFrame({ children, footer }: { children: React.ReactNode; footer: React.ReactNode }) {
  const t = await getTranslations("home.studio");
  return (
    <div className="min-h-dvh bg-canvas p-4 sm:p-6 lg:p-8">
      <header className="mx-auto flex max-w-7xl items-center justify-between gap-5 px-2 pb-6">
        <Link href="/"><Brand /></Link>
        <Link href="/about" className="text-sm text-muted-foreground underline-offset-4 hover:underline">{t("about")}</Link>
      </header>
      <main className="mx-auto grid min-h-[calc(100dvh-8rem)] max-w-7xl overflow-hidden rounded-3xl border bg-card lg:grid-cols-2">
        <div className="suite-auth-board hidden flex-col justify-between border-r p-10 lg:flex xl:p-14">
          <div><p className="suite-kicker text-white/65">{t("eyebrow")}</p><h2 className="mt-6 max-w-lg font-display text-5xl font-semibold leading-[1.08] tracking-tight">{t("headline")}</h2></div>
          <StudioStoryboard className="my-8" />
          <p className="max-w-md text-base leading-7 text-white/70">{t("description")}</p>
        </div>
        <div className="flex items-center justify-center px-6 py-12 sm:px-12">
          <div className="w-full max-w-sm">{children}<p className="mt-8 text-sm text-muted-foreground">{footer}</p></div>
        </div>
      </main>
    </div>
  );
}
