import React from "react";
import { Link } from "react-router-dom";
import { ArrowRight, BellRing, Copy, FileSearch, Gauge, MapPin, Scale, ScrollText } from "lucide-react";
import { CityPattern } from "../components/CityPattern";
import { Logo } from "../components/ui";
import { ThemeToggle } from "../layouts/AppLayout";

const STEPS = [
  ["Report", "Describe the issue, mark the place on a map, and add a photo if you have one."],
  ["Review", "Check the suggested category, severity and wording. You decide what is sent."],
  ["Follow", "See who received it, when it was acknowledged, and every deadline."],
  ["Confirm", "Close the complaint when the fix holds, or send it back when it does not."],
];
const FEATURES: [React.ElementType, string, string][] = [
  [Copy, "Duplicate check", "New reports are compared with nearby ones by text, distance and category."],
  [Gauge, "Priority you can read", "Five weighted factors produce the score, and each one is shown."],
  [BellRing, "Deadlines that act", "A missed acknowledgement or resolution goes to the department head automatically."],
  [FileSearch, "Early risk warnings", "Complaints likely to run late are flagged, with the reasons behind the estimate."],
  [Scale, "Ward equity", "Spot wards where reporting suddenly drops, and compare late rates between wards."],
  [ScrollText, "Full record", "Assignments, status changes and escalations are kept in one timeline."],
];

export const LandingPage: React.FC = () => (
  <div className="min-h-screen">
    <main>
    <div className="relative overflow-hidden bg-[#0d1230] text-white">
      <div aria-hidden className="absolute inset-0 bg-[radial-gradient(60%_80%_at_80%_0%,rgba(99,102,241,.35),transparent)]" />
      <header className="relative mx-auto flex h-20 max-w-7xl items-center justify-between px-4 sm:px-8">
        <Logo light />
        <nav aria-label="Account" className="flex items-center gap-1 sm:gap-2">
          <span className="[&_button]:text-white [&_button:hover]:bg-white/10 [&_button:hover]:text-white"><ThemeToggle /></span>
          <Link to="/login" className="btn text-white hover:bg-white/10">Sign in</Link>
          <Link to="/register" className="btn hidden bg-white text-[#0d1230] hover:bg-indigo-100 sm:inline-flex">Create account</Link>
        </nav>
      </header>
      <div className="relative mx-auto grid max-w-7xl items-end gap-10 px-4 pt-12 sm:px-8 lg:grid-cols-[1.05fr_1fr] lg:pt-20">
        <div className="pb-14 lg:pb-28">
          <h1 className="text-4xl font-semibold leading-[1.08] sm:text-6xl">Report a civic issue. See it through.</h1>
          <p className="mt-6 max-w-xl text-base leading-relaxed text-indigo-100/90 sm:text-lg">
            CivicAI sends each complaint to the right department, tracks its deadlines, and escalates it when they are missed.
          </p>
          <div className="mt-9 flex flex-wrap gap-3">
            <Link to="/register" className="btn min-h-[48px] bg-white px-6 text-[#0d1230] hover:bg-indigo-100">Report an issue <ArrowRight className="h-4 w-4" /></Link>
            <Link to="/login" className="btn min-h-[48px] border border-white/25 px-6 text-white hover:bg-white/10">Track a complaint</Link>
          </div>
        </div>
        <CityPattern className="h-56 w-full sm:h-72 lg:h-[420px]" />
      </div>
    </div>

      <section aria-labelledby="how" className="mx-auto max-w-7xl px-4 py-16 sm:px-8 sm:py-24">
        <h2 id="how" className="text-2xl font-semibold sm:text-3xl">From report to repair</h2>
        <ol className="mt-10 grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map(([title, text], i) => (
            <li key={title} className="border-t-2 border-solid pt-5">
              <p className="text-sm font-medium tabular-nums text-brand">Step {i + 1}</p>
              <h3 className="mt-2 text-lg font-semibold">{title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-muted">{text}</p>
            </li>
          ))}
        </ol>
      </section>
      <section aria-labelledby="features" className="border-y border-line bg-surface">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-8 sm:py-24">
          <h2 id="features" className="max-w-xl text-2xl font-semibold sm:text-3xl">Accountable at every step</h2>
          <div className="mt-10 grid gap-x-10 gap-y-10 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(([Icon, title, text]) => (
              <div key={title} className="flex gap-4">
                <span aria-hidden className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand/10 text-brand"><Icon className="h-5 w-5" /></span>
                <div><h3 className="font-semibold">{title}</h3><p className="mt-1.5 text-sm leading-relaxed text-muted">{text}</p></div>
              </div>
            ))}
          </div>
        </div>
      </section>
    </main>
    <footer className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-10 text-sm text-muted sm:px-8">
      <p className="flex items-center gap-2"><MapPin aria-hidden className="h-4 w-4" /> Academic prototype. Not connected to a real municipal service.</p>
      <Link to="/login" className="link">Staff sign in</Link>
    </footer>
  </div>
);
