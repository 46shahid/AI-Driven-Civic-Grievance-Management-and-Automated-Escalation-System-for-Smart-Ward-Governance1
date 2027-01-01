import React from "react";
import { useAuth } from "../context/AuthContext";
import { useTheme, type ThemeChoice } from "../context/ThemeContext";
import { ROLE, initials } from "../layouts/AppLayout";
import { Card, PageHeader } from "../components/ui";

const THEMES: [ThemeChoice, string][] = [["light", "Light"], ["dark", "Dark"], ["system", "Match device"]];

export const ProfilePage: React.FC = () => {
  const user = useAuth().user!;
  const { choice, setChoice } = useTheme();
  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader title="Profile and settings" />
      <div className="space-y-6">
        <Card>
          <div className="flex items-center gap-4">
            <span aria-hidden className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-brand/10 text-lg font-semibold text-brand">{initials(user.name)}</span>
            <div className="min-w-0"><h2 className="truncate text-lg font-semibold">{user.name}</h2><p className="truncate text-sm text-muted">{user.email}</p><p className="text-sm text-muted">{ROLE[user.role]}</p></div>
          </div>
        </Card>
        <Card title="Appearance" description="Saved on this device.">
          <fieldset><legend className="sr-only">Theme</legend>
            <div className="grid grid-cols-3 gap-3">
              {THEMES.map(([value, label]) => (
                <label key={value} className={`flex min-h-[48px] cursor-pointer items-center justify-center rounded-xl border px-2 text-center text-sm font-medium transition-colors focus-within:ring-2 focus-within:ring-brand ${choice === value ? "border-brand bg-brand/10 text-brand" : "border-line hover:bg-raised"}`}>
                  <input type="radio" name="theme" className="sr-only" checked={choice === value} onChange={() => setChoice(value)} />{label}
                </label>
              ))}
            </div>
          </fieldset>
        </Card>
      </div>
    </div>
  );
};
