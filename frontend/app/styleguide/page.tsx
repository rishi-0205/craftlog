"use client";

import { Dock } from "@/components/dock/Dock";
import { DockTile } from "@/components/dock/DockTile";
import { MicButton } from "@/components/dock/MicButton";
import { TextComposer } from "@/components/dock/TextComposer";
import { ModeSwitch } from "@/components/shell/ModeSwitch";
import { TopBar } from "@/components/shell/TopBar";
import { Avatar } from "@/components/ui/Avatar";
import { Button } from "@/components/ui/Button";
import {
  Camera,
  Close,
  Keyboard,
  Spinner,
  Waveform,
} from "@/components/ui/icons";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { UI } from "@/lib/strings";

const typeClasses = [
  "type-tab",
  "type-chat",
  "type-card-title",
  "type-vehicle-no",
  "type-vehicle-name",
  "type-vehicle-brand",
  "type-problems-label",
  "type-problem",
  "type-btn",
  "type-input",
] as const;

const buttonVariants = ["primary", "secondary", "ghost", "outline"] as const;
const buttonSizes = ["sm", "md", "lg"] as const;
const iconComponents = [Keyboard, Close, Camera, Waveform, Spinner] as const;

export default function StyleguidePage() {
  const noop = () => {};

  return (
    <main className="no-scrollbar flex h-full w-full flex-col gap-10 overflow-y-auto px-4 pb-8 pt-6">
      <header className="flex items-center justify-between gap-4">
        <h1 className="font-serif text-title italic">{UI.styleguide.title}</h1>
        <ThemeToggle />
      </header>

      <section className="flex flex-col gap-3">
        <h2 className="text-title font-semibold">{UI.styleguide.type}</h2>
        {typeClasses.map((typeClass) => (
          <div key={typeClass} className="border-b border-line pb-2">
            <p className={typeClass}>{UI.styleguide.sample}</p>
            <span className="text-caption text-muted">{typeClass}</span>
          </div>
        ))}
        <p lang="hi" className="type-chat">
          {UI.styleguide.hindi}
        </p>
      </section>

      <section className="flex flex-col gap-4">
        <h2 className="text-title font-semibold">{UI.styleguide.buttons}</h2>
        {buttonSizes.map((size) => (
          <div key={size} className="flex flex-wrap items-center gap-3">
            {buttonVariants.map((variant) => (
              <Button key={variant} variant={variant} size={size}>
                {variant}
              </Button>
            ))}
          </div>
        ))}
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-title font-semibold">{UI.styleguide.icons}</h2>
        <div className="flex flex-wrap items-center gap-4">
          {iconComponents.map((Icon) => (
            <Icon key={Icon.name} className="h-6 w-6" />
          ))}
        </div>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-title font-semibold">{UI.styleguide.avatar}</h2>
        <div className="flex items-center gap-4">
          <Avatar onPress={noop} />
          <ModeSwitch
            mode="scribe"
            onChange={noop}
            unread={{ scribe: true, mentor: false }}
          />
        </div>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-title font-semibold">{UI.styleguide.topBar}</h2>
        <div className="overflow-hidden rounded-card border border-line">
          <TopBar
            mode="mentor"
            onChange={noop}
            unread={{ scribe: false, mentor: true }}
          />
        </div>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-title font-semibold">{UI.styleguide.dockTiles}</h2>
        <div className="flex gap-2">
          <DockTile icon={Keyboard} label={UI.keyboard} onPress={noop} active />
          <DockTile
            icon={Close}
            label={UI.newSession}
            onPress={noop}
            active={false}
          />
        </div>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-title font-semibold">{UI.styleguide.mic}</h2>
        <MicButton state="idle" onPressStart={noop} onPressEnd={noop} />
        <div className="overflow-hidden rounded-card border border-line">
          <TextComposer onSend={noop} />
        </div>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-title font-semibold">{UI.styleguide.dock}</h2>
        <div className="overflow-hidden rounded-card border border-line">
          <Dock
            state="idle"
            onPressStart={noop}
            onPressEnd={noop}
            onKeyboard={noop}
            onNewSession={noop}
            keyboardActive={false}
          />
        </div>
      </section>
    </main>
  );
}
