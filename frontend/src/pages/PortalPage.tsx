import {
  CalendarDays,
  ChevronRight,
  ClipboardList,
  CreditCard,
  Globe,
  GraduationCap,
  House,
  LogOut,
  MailOpen,
  Menu,
  MessageCircleQuestion,
  Phone,
  Search,
  Server,
  SlidersHorizontal,
  User,
  WandSparkles,
} from "lucide-react"
import { useState, type ReactNode } from "react"

import { AssistantPanel } from "@/components/assistant/AssistantPanel"
import type { StudentProfile } from "@/lib/api"
import { cn } from "@/lib/utils"

// Demo data. In production the portal supplies the signed-in student's profile.
const PROFILE: StudentProfile = {
  programme: "undergraduate",
  department: "Computer Engineering",
  entry_year: "2022",
}

type Lang = "tr" | "en"

// Portal chrome only; the Regulation Assistant itself answers in English.
type PortalText = {
  portal: [string, string]
  nav: string[]
  assistant: string
  newBadge: string
  courses: string
  news: string
  applications: string
  mail: string
  advisor: string
  standing: string
  cgpa: string
  pastDebt: string
  dormDebt: string
  contacts: string
  switchLanguage: string
  courseList: [string, string][]
  newsList: [string, string, string][]
  mailList: [string, string, string][]
}

const TEXT: Record<Lang, PortalText> = {
  tr: {
    portal: ["Öğrenci", "Portalı"],
    nav: [
      "Anasayfa",
      "Kişisel Bilgi",
      "Akademik",
      "Finansal",
      "Başvurular",
      "Akademik Takvim",
      "Akademik İletişimlerim",
    ],
    assistant: "Mevzuat Asistanı",
    newBadge: "YENİ",
    courses: "Dönem Dersleri",
    news: "Haberler",
    applications: "Başvurular",
    mail: "E-postam",
    advisor: "Danışman: DR. AD SOYAD",
    standing: "ÜST SINIF KAYITLI",
    cgpa: "3,10",
    pastDebt: "Geçmiş Borç",
    dormDebt: "Yurt Borç",
    contacts: "Akademik İletişimlerim",
    switchLanguage: "Switch to English",
    courseList: [
      ["Deep Learning", "AING421 PROFESÖR DR. HAKAN ALTINÇAY"],
      ["Summer Training", "CMSE400 PROFESÖR DR. GÜRCÜ ÖZ"],
      ["Graduation Project - I", "CMSE405 YARDIMCI DOÇENT DR. AHMET ÜNVEREN"],
      ["Embedded System Design", "CMSE423 HAMİDREZA RAHİMİ"],
    ],
    newsList: [
      [
        "DAÜ Engelli Öğrenci Birimi’nden duyuru",
        "Doğu Akdeniz Üniversitesi (DAÜ) Engelli Öğrenci Birimi, üniversite öğrencilerine yönelik",
        "16.10.2026",
      ],
      [
        "DAÜ’de Serebral Palside Rehabilitasyon",
        "Doğu Akdeniz Üniversitesi’nde (DAÜ), 6 Ekim Dünya Serebral Palsi Günü",
        "16.10.2026",
      ],
      [
        "DAÜ 6. Uluslararası Nurten Aksu Sempozyumu",
        "Doğu Akdeniz Üniversitesi (DAÜ) Mimarlık Fakültesi, İç Mimarlık Bölümü",
        "16.10.2026",
      ],
      [
        "DAÜ ile KKTC Bayındırlık ve Ulaştırma Bakanlığı",
        "Doğu Akdeniz Üniversitesi (DAÜ) ile Kuzey Kıbrıs Türk Cumhuriyeti",
        "15.10.2026",
      ],
    ],
    mailList: [
      ["Öğrenci İşleri", "Ders Ekle-Bırak Duyurusu", "18.10.2026"],
      [
        "Acil Kan İhtiyaç Duyurusu",
        "Public Relations Announcement",
        "16.10.2026",
      ],
      ["Halkla İlişkiler", "Public Relations Announcement", "16.10.2026"],
    ],
  },
  en: {
    portal: ["Student", "Portal"],
    nav: [
      "Home",
      "Personal Information",
      "Academic",
      "Financial",
      "Applications",
      "Academic Calendar",
      "My Academic Contacts",
    ],
    assistant: "Regulation Assistant",
    newBadge: "NEW",
    courses: "Semester Courses",
    news: "News",
    applications: "Applications",
    mail: "My E-mail",
    advisor: "Advisor: DR. NAME SURNAME",
    standing: "REGISTERED · UPPER CLASS",
    cgpa: "3.10",
    pastDebt: "Past Due Balance",
    dormDebt: "Dormitory Balance",
    contacts: "My Academic Contacts",
    switchLanguage: "Türkçeye geç",
    courseList: [
      ["Deep Learning", "AING421 PROF. DR. HAKAN ALTINÇAY"],
      ["Summer Training", "CMSE400 PROF. DR. GÜRCÜ ÖZ"],
      ["Graduation Project - I", "CMSE405 ASST. PROF. DR. AHMET ÜNVEREN"],
      ["Embedded System Design", "CMSE423 HAMİDREZA RAHİMİ"],
    ],
    newsList: [
      [
        "Announcement from the EMU Disabled Students Unit",
        "The Eastern Mediterranean University (EMU) Disabled Students Unit invites all students",
        "16.10.2026",
      ],
      [
        "Cerebral Palsy Rehabilitation at EMU",
        "Eastern Mediterranean University (EMU) marked World Cerebral Palsy Day on 6 October",
        "16.10.2026",
      ],
      [
        "EMU 6th International Nurten Aksu Symposium",
        "EMU Faculty of Architecture, Department of Interior Architecture",
        "16.10.2026",
      ],
      [
        "EMU and the TRNC Ministry of Public Works and Transport",
        "Eastern Mediterranean University (EMU) and the Turkish Republic of Northern Cyprus",
        "15.10.2026",
      ],
    ],
    mailList: [
      ["Student Affairs", "Add-Drop Announcement", "18.10.2026"],
      [
        "Urgent Blood Donation Call",
        "Public Relations Announcement",
        "16.10.2026",
      ],
      ["Public Relations", "Public Relations Announcement", "16.10.2026"],
    ],
  },
}

const NAV = [
  { icon: House, active: true },
  { icon: User, submenu: true },
  { icon: GraduationCap, submenu: true },
  { icon: CreditCard },
  { icon: ClipboardList, submenu: true },
  { icon: CalendarDays },
  { icon: Phone },
]

function initialLang(): Lang {
  // ?lang=en opens the portal in English (used for report screenshots).
  return new URLSearchParams(window.location.search).get("lang") === "en"
    ? "en"
    : "tr"
}

export function PortalPage() {
  const [assistantOpen, setAssistantOpen] = useState(
    () => !!window.history.state?.sourceReturn
  )
  const [lang, setLang] = useState<Lang>(initialLang)
  const t = TEXT[lang]

  return (
    <div lang={lang} className="flex min-h-svh bg-[#f4f6fa] text-[#16406f]">
      <aside className="hidden w-80 shrink-0 flex-col gap-5 bg-[#16406f] px-4 py-3 text-white md:flex">
        <div className="flex items-center gap-4 px-1">
          <img
            src="/emu-logo.png"
            alt="Eastern Mediterranean University"
            className="size-24 shrink-0 rounded-full bg-white p-1"
          />
          <p className="font-serif text-4xl leading-tight">
            {t.portal[0]}
            <br />
            {t.portal[1]}
          </p>
        </div>

        <div className="flex items-center gap-3 rounded-2xl bg-[#0f3157] p-4">
          <span className="grid size-14 place-items-center rounded-full bg-[#d9e2ef] text-xl text-[#16406f]">
            AY
          </span>
          <div className="flex-1">
            <p className="leading-tight font-semibold">
              AYŞE
              <br />
              YILMAZ
            </p>
            <p className="text-sm text-white/80">22001234</p>
          </div>
          <SlidersHorizontal className="size-5" />
        </div>

        <nav className="flex flex-col gap-1">
          {NAV.map((item, i) => (
            <a
              key={t.nav[i]}
              href="#"
              className={cn(
                "flex items-center gap-4 rounded-xl px-4 py-3 text-lg",
                item.active ? "bg-white/15" : "hover:bg-white/10"
              )}
            >
              <item.icon className="size-6" />
              <span className="flex-1">{t.nav[i]}</span>
              {item.submenu && <ChevronRight className="size-5" />}
            </a>
          ))}
          <button
            type="button"
            onClick={() => setAssistantOpen(true)}
            className="mt-3 flex items-center gap-4 rounded-xl border border-white/20 bg-white/5 px-4 py-3 text-left text-lg hover:bg-white/10"
          >
            <WandSparkles className="size-6" />
            <span className="flex-1">{t.assistant}</span>
            <span className="rounded-md bg-[#2bb07f] px-2 py-0.5 text-xs font-bold">
              {t.newBadge}
            </span>
          </button>
        </nav>
      </aside>

      <div className="min-w-0 flex-1">
        <header className="flex items-center justify-between px-10 py-6 text-slate-600">
          <div className="flex gap-6">
            <Menu className="size-7" />
            <Search className="size-7" />
          </div>
          <div className="flex items-center gap-6">
            <button
              type="button"
              aria-label={t.switchLanguage}
              title={t.switchLanguage}
              onClick={() => setLang(lang === "tr" ? "en" : "tr")}
              className="flex items-center gap-1.5 rounded-lg p-1 text-sm font-semibold hover:text-[#16406f]"
            >
              <Globe className="size-7" />
              {lang.toUpperCase()}
            </button>
            <Server className="size-7" />
            <LogOut className="size-7" />
          </div>
        </header>

        <main className="grid grid-cols-1 gap-8 px-10 pb-10 lg:grid-cols-2 xl:grid-cols-3">
          <Panel title={t.courses}>
            {t.courseList.map(([name, detail]) => (
              <div
                key={name}
                className="border-b border-slate-200 px-1 py-3 last:border-0"
              >
                <p className="text-lg font-medium">{name}</p>
                <p className="text-xs tracking-wide text-slate-500">{detail}</p>
              </div>
            ))}
          </Panel>

          <Panel title={t.news}>
            {t.newsList.map(([title, summary, date]) => (
              <div
                key={title}
                className="border-b border-slate-200 px-1 py-3 last:border-0"
              >
                <div className="flex items-baseline justify-between gap-3">
                  <p className="truncate text-lg font-medium">{title}</p>
                  <span className="shrink-0 text-xs text-slate-500">
                    {date}
                  </span>
                </div>
                <p className="truncate text-xs text-slate-500">{summary}</p>
              </div>
            ))}
          </Panel>

          <Panel title={t.applications} />

          <Panel title={t.mail}>
            {t.mailList.map(([sender, subject, date]) => (
              <div
                key={`${sender}-${subject}`}
                className="flex items-center gap-4 border-b border-slate-200 py-3 last:border-0"
              >
                <span className="grid size-12 shrink-0 place-items-center rounded-lg bg-slate-100">
                  <MailOpen className="size-6" />
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex justify-between gap-3 text-xs text-slate-500">
                    <span>{sender}</span>
                    <span>{date}</span>
                  </div>
                  <p className="truncate text-lg font-medium">{subject}</p>
                </div>
              </div>
            ))}
          </Panel>

          <div className="space-y-2">
            <div className="rounded-xl bg-gradient-to-br from-[#4a6fae] to-[#6a8cc4] p-8 text-white">
              <div className="flex justify-between">
                <p className="text-xl font-medium">Academic Status</p>
                <div className="text-right">
                  <p className="text-sm">CGPA</p>
                  <p className="text-3xl font-semibold">{t.cgpa}</p>
                </div>
              </div>
              <p className="mt-2 text-sm">{t.advisor}</p>
              <span className="mt-3 inline-block rounded bg-[#2bb07f] px-2 py-0.5 text-xs font-bold tracking-wide">
                {t.standing}
              </span>
            </div>
            <div className="flex justify-between rounded-xl bg-[#2fa97c] p-6 text-white">
              <div className="space-y-4 text-lg">
                <p>
                  {t.pastDebt}
                  <br />–
                </p>
                <p>
                  {t.dormDebt}
                  <br />–
                </p>
              </div>
              <span className="grid size-14 place-items-center rounded-xl bg-white/20">
                <CreditCard className="size-7" />
              </span>
            </div>
          </div>
        </main>
      </div>

      {assistantOpen ? (
        <AssistantPanel
          profile={PROFILE}
          contactsLabel={t.contacts}
          onClose={() => setAssistantOpen(false)}
        />
      ) : (
        <div className="fixed right-8 bottom-8 flex items-center gap-3">
          <button
            type="button"
            onClick={() => setAssistantOpen(true)}
            className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-medium shadow-md"
          >
            Ask about EMU regulations
          </button>
          <button
            type="button"
            aria-label="Open Regulation Assistant"
            onClick={() => setAssistantOpen(true)}
            className="grid size-16 place-items-center rounded-full bg-[#16406f] text-white shadow-xl hover:bg-[#1d5592]"
          >
            <MessageCircleQuestion className="size-8" />
          </button>
        </div>
      )}
    </div>
  )
}

function Panel({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <section className="min-h-[420px] rounded-xl border border-slate-200 bg-white px-8 py-6">
      <h2 className="mb-3 text-2xl font-medium text-[#1a7fd4]">{title}</h2>
      {children}
    </section>
  )
}
