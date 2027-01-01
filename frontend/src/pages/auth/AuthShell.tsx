import React from "react";
import { Link } from "react-router-dom";
import { CityPattern } from "../../components/CityPattern";
import { Logo } from "../../components/ui";
import { ThemeToggle } from "../../layouts/AppLayout";

export const AuthShell: React.FC<{ title: string; description: string; children: React.ReactNode }> = ({ title, description, children }) => (
  <div className="grid min-h-screen lg:grid-cols-[1fr_1.05fr]">
    <div className="flex flex-col px-4 py-5 sm:px-10">
      <header className="flex items-center justify-between"><Link to="/" className="rounded-lg"><Logo /></Link><ThemeToggle /></header>
      <main className="mx-auto flex w-full max-w-sm flex-1 animate-rise flex-col justify-center py-10">
        <h1 className="text-2xl font-semibold">{title}</h1>
        <p className="mb-8 mt-2 text-sm text-muted">{description}</p>
        {children}
      </main>
    </div>
    <div aria-hidden className="relative hidden flex-col justify-end overflow-hidden bg-[#0d1230] lg:flex">
      <div className="absolute inset-0 bg-[radial-gradient(70%_60%_at_70%_10%,rgba(99,102,241,.4),transparent)]" />
      <CityPattern className="relative h-[62%] w-full" />
    </div>
  </div>
);
