import * as React from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { Command } from "cmdk";
import { BarChart3, Cpu, Download, Radio, ShieldCheck, SlidersHorizontal } from "lucide-react";
import type { DataMode, ForecastModel, RiskMode, SchedulingPolicy } from "@/lib/api";

interface CommandMenuProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onModeChange: (mode: DataMode) => void;
  onModelChange: (model: ForecastModel) => void;
  onPolicyChange: (policy: SchedulingPolicy) => void;
  onRiskChange: (risk: RiskMode) => void;
  onPresetSelect: (presetId: string) => void;
  onOpenBenchmarks: () => void;
  onExportCsv: () => void;
  onExportJson: () => void;
}

export function CommandMenu({
  open,
  onOpenChange,
  onModeChange,
  onModelChange,
  onPolicyChange,
  onRiskChange,
  onPresetSelect,
  onOpenBenchmarks,
  onExportCsv,
  onExportJson,
}: CommandMenuProps) {
  React.useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        onOpenChange(!open);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onOpenChange]);

  const run = (fn: () => void) => {
    fn();
    onOpenChange(false);
  };

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/40 backdrop-blur-[1px]" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed left-1/2 top-[18%] z-50 w-[min(520px,92vw)] -translate-x-1/2 rounded-lg border border-[var(--border)] bg-[var(--surface)] shadow-xl"
        >
          <Dialog.Title className="visually-hidden">Hızlı Komut Menüsü</Dialog.Title>
          <Command label="Hızlı komutlar">
            <Command.Input placeholder="Komut, iş profili veya model ara..." />
            <Command.List>
              <Command.Empty>Eşleşen komut bulunamadı.</Command.Empty>

              <Command.Group heading="Veri Kaynağı & Model">
                <Command.Item onSelect={() => run(() => onModeChange("live"))}>
                  <span className="inline-flex items-center gap-2">
                    <Radio className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />
                    Canlı EPİAŞ + Open-Meteo Modu
                  </span>
                  <span className="text-xs text-[var(--muted)]">Live</span>
                </Command.Item>
                <Command.Item onSelect={() => run(() => onModeChange("replay"))}>
                  <span className="inline-flex items-center gap-2">
                    <SlidersHorizontal className="h-4 w-4 text-[var(--muted)]" aria-hidden="true" />
                    Görülmemiş Test Replay Modu
                  </span>
                  <span className="text-xs text-[var(--muted)]">2025</span>
                </Command.Item>
                <Command.Item onSelect={() => run(() => onModelChange("cnn_lstm"))}>
                  <span>Model: CNN-LSTM (En iyi 1–72s RMSE)</span>
                </Command.Item>
                <Command.Item onSelect={() => run(() => onModelChange("tft"))}>
                  <span>Model: Temporal Fusion Transformer (En iyi PI80)</span>
                </Command.Item>
              </Command.Group>

              <Command.Group heading="İş Profilleri">
                <Command.Item onSelect={() => run(() => onPresetSelect("h100"))}>
                  <span className="inline-flex items-center gap-2">
                    <Cpu className="h-4 w-4 text-[var(--muted)]" aria-hidden="true" />
                    8×H100 Eğitim Düğümü (7.8 kW)
                  </span>
                </Command.Item>
                <Command.Item onSelect={() => run(() => onPresetSelect("a100"))}>
                  <span className="inline-flex items-center gap-2">
                    <Cpu className="h-4 w-4 text-[var(--muted)]" aria-hidden="true" />
                    4×A100 Fine-Tuning (3.2 kW)
                  </span>
                </Command.Item>
                <Command.Item onSelect={() => run(() => onPresetSelect("etl"))}>
                  <span className="inline-flex items-center gap-2">
                    <Cpu className="h-4 w-4 text-[var(--muted)]" aria-hidden="true" />
                    Toplu Veri / ETL Kümesi (15.0 kW)
                  </span>
                </Command.Item>
              </Command.Group>

              <Command.Group heading="Politika, Risk & Dışa Aktarma">
                <Command.Item onSelect={() => run(() => onPolicyChange("pause_resume"))}>
                  <span>Politika: Pause &amp; Resume (Exact DP)</span>
                </Command.Item>
                <Command.Item onSelect={() => run(() => onPolicyChange("flexible_start"))}>
                  <span>Politika: Flexible Start (Kesintisiz)</span>
                </Command.Item>
                <Command.Item onSelect={() => run(() => onRiskChange("p90"))}>
                  <span className="inline-flex items-center gap-2">
                    <ShieldCheck className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />
                    Risk-Duyarlı P90 Üst Sınır Zamanlaması
                  </span>
                </Command.Item>
                <Command.Item onSelect={() => run(onOpenBenchmarks)}>
                  <span className="inline-flex items-center gap-2">
                    <BarChart3 className="h-4 w-4 text-[var(--muted)]" aria-hidden="true" />
                    M1–M4 Model Metrikleri &amp; SHAP Açıklamaları
                  </span>
                </Command.Item>
                <Command.Item onSelect={() => run(onExportCsv)}>
                  <span className="inline-flex items-center gap-2">
                    <Download className="h-4 w-4 text-[var(--muted)]" aria-hidden="true" />
                    Çalışma Planını CSV İndir
                  </span>
                </Command.Item>
                <Command.Item onSelect={() => run(onExportJson)}>
                  <span className="inline-flex items-center gap-2">
                    <Download className="h-4 w-4 text-[var(--muted)]" aria-hidden="true" />
                    Emisyon Raporunu JSON İndir
                  </span>
                </Command.Item>
              </Command.Group>
            </Command.List>
          </Command>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
