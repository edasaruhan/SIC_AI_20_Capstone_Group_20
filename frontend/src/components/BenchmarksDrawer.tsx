import * as React from "react";
import { Drawer } from "vaul";
import { X } from "lucide-react";
import { fetchMetricsSummary } from "@/lib/api";
import { Button, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/primitives";

interface BenchmarksDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function BenchmarksDrawer({ open, onOpenChange }: BenchmarksDrawerProps) {
  const [metrics, setMetrics] = React.useState<Record<string, any> | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!open || metrics) return;
    fetchMetricsSummary()
      .then(setMetrics)
      .catch((e) => setError(e instanceof Error ? e.message : "Yüklenemedi"));
  }, [open, metrics]);

  const m1 = metrics?.m1_validation?.overall;
  const hfStress = metrics?.phase4_dl_and_stress_test?.historical_forecast_stress_test;
  const shap24 = metrics?.shap_top_features?.h24_top10 ?? [];
  const shap72 = metrics?.shap_top_features?.h72_top10 ?? [];
  const simHf = metrics?.phase5_scheduler_simulation?.historical_forecast_simulation;

  return (
    <Drawer.Root open={open} onOpenChange={onOpenChange} direction="right">
      <Drawer.Portal>
        <Drawer.Overlay className="fixed inset-0 z-40 bg-black/35" />
        <Drawer.Content className="fixed inset-y-0 right-0 z-50 flex w-[min(560px,95vw)] flex-col border-l border-[var(--border)] bg-[var(--surface)] outline-none">
          <div className="flex items-center justify-between border-b border-[var(--border)] px-5 py-3.5">
            <div>
              <Drawer.Title className="text-sm font-semibold text-[var(--ink)]">
                Doğrulanmış Model &amp; Simülasyon Metrikleri (M1–M4)
              </Drawer.Title>
              <Drawer.Description className="text-xs text-[var(--muted)]">
                Görülmemiş 2025 test seti ve Open-Meteo Historical Forecast sonuçları
              </Drawer.Description>
            </div>
            <Button
              variant="ghost"
              size="icon"
              aria-label="Paneli kapat"
              onClick={() => onOpenChange(false)}
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </Button>
          </div>

          <div className="flex-1 overflow-y-auto p-5">
            {error && (
              <div role="alert" className="rounded-md border border-[var(--border)] p-3 text-sm text-[var(--warn)]">
                {error}
              </div>
            )}

            {!metrics && !error && (
              <div className="space-y-3" aria-busy="true">
                <div className="h-16 animate-pulse rounded bg-[var(--surface-subtle)]" />
                <div className="h-40 animate-pulse rounded bg-[var(--surface-subtle)]" />
              </div>
            )}

            {metrics && (
              <Tabs defaultValue="models" className="space-y-4">
                <TabsList>
                  <TabsTrigger value="models">M1–M3 Doğruluk</TabsTrigger>
                  <TabsTrigger value="shap">SHAP Önem</TabsTrigger>
                  <TabsTrigger value="sim">M4 Simülatör</TabsTrigger>
                </TabsList>

                <TabsContent value="models" className="space-y-4">
                  {m1 && (
                    <div className="grid grid-cols-3 gap-2.5">
                      <div className="rounded-md border border-[var(--border)] p-3">
                        <div className="text-xs text-[var(--muted)]">M1 Elek. Maps Farkı</div>
                        <div className="font-mono-num mt-1 text-lg font-semibold text-[var(--accent)]">
                          +{m1.average_difference_pct}%
                        </div>
                      </div>
                      <div className="rounded-md border border-[var(--border)] p-3">
                        <div className="text-xs text-[var(--muted)]">Korelasyon (r)</div>
                        <div className="font-mono-num mt-1 text-lg font-semibold text-[var(--ink)]">
                          {m1.pearson_r}
                        </div>
                      </div>
                      <div className="rounded-md border border-[var(--border)] p-3">
                        <div className="text-xs text-[var(--muted)]">Saatlik MAPE</div>
                        <div className="font-mono-num mt-1 text-lg font-semibold text-[var(--ink)]">
                          %{m1.mape_pct}
                        </div>
                      </div>
                    </div>
                  )}

                  {hfStress && (
                    <div>
                      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-[var(--muted)]">
                        Gerçekçi Hava Tahmini Testi (Historical Forecast MAPE / RMSE)
                      </h3>
                      <div className="overflow-x-auto rounded-md border border-[var(--border)]">
                        <table className="w-full text-left text-xs">
                          <thead className="bg-[var(--surface-subtle)] text-[var(--muted)]">
                            <tr>
                              <th scope="col" className="px-3 py-2">Model</th>
                              <th scope="col" className="px-3 py-2">24s</th>
                              <th scope="col" className="px-3 py-2">48s</th>
                              <th scope="col" className="px-3 py-2">72s</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[var(--border)] font-mono-num">
                            {(["lightgbm", "xgboost", "cnn_lstm", "tft"] as const).map((k) => (
                              <tr key={k}>
                                <th scope="row" className="px-3 py-2 font-sans font-medium uppercase">
                                  {k.replace("_", "-")}
                                </th>
                                {(["24h", "48h", "72h"] as const).map((h) => (
                                  <td key={h} className="px-3 py-2">
                                    %{hfStress[k][h].mape_pct} · {hfStress[k][h].rmse}
                                  </td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}
                </TabsContent>

                <TabsContent value="shap" className="space-y-4">
                  {[
                    { title: "24 Saat Tahmini — En Etkili 6 Öznitelik (Mean |SHAP|)", items: shap24.slice(0, 6) },
                    { title: "72 Saat Tahmini — En Etkili 6 Öznitelik (Mean |SHAP|)", items: shap72.slice(0, 6) },
                  ].map((group) => {
                    const maxV = Math.max(...group.items.map((x: any) => x.mean_abs_shap), 1);
                    return (
                      <div key={group.title} className="space-y-2">
                        <h3 className="text-xs font-semibold text-[var(--ink)]">{group.title}</h3>
                        {group.items.map((item: any) => (
                          <div key={item.feature} className="space-y-1">
                            <div className="flex justify-between text-xs">
                              <span className="font-mono-num text-[var(--ink)]">{item.feature}</span>
                              <span className="font-mono-num text-[var(--muted)]">
                                {item.mean_abs_shap.toFixed(2)} g/kWh
                              </span>
                            </div>
                            <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--surface-subtle)]">
                              <div
                                className="h-full rounded-full bg-[var(--accent)]"
                                style={{ width: `${(item.mean_abs_shap / maxV) * 100}%` }}
                              />
                            </div>
                          </div>
                        ))}
                      </div>
                    );
                  })}
                </TabsContent>

                <TabsContent value="sim" className="space-y-4">
                  {simHf && (
                    <>
                      <div className="overflow-x-auto rounded-md border border-[var(--border)]">
                        <table className="w-full text-left text-xs">
                          <thead className="bg-[var(--surface-subtle)] text-[var(--muted)]">
                            <tr>
                              <th scope="col" className="px-3 py-2">Deadline</th>
                              <th scope="col" className="px-3 py-2">Flexible Start</th>
                              <th scope="col" className="px-3 py-2">Pause &amp; Resume</th>
                              <th scope="col" className="px-3 py-2">Oracle Üst Sınır</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[var(--border)] font-mono-num">
                            {(["12h", "24h", "48h", "72h"] as const).map((dl) => (
                              <tr key={dl}>
                                <th scope="row" className="px-3 py-2 font-sans font-medium">{dl}</th>
                                <td className="px-3 py-2 text-[var(--accent)]">
                                  -%{simHf.by_deadline[dl].flexible_start.cnn_lstm_p50.co2_savings_pct}
                                </td>
                                <td className="px-3 py-2 font-semibold text-[var(--accent)]">
                                  -%{simHf.by_deadline[dl].pause_resume.cnn_lstm_p50.co2_savings_pct}
                                </td>
                                <td className="px-3 py-2 text-[var(--muted)]">
                                  -%{simHf.by_deadline[dl].pause_resume.oracle.co2_savings_pct}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>

                      <div className="rounded-md border border-[var(--border)] p-3 text-xs text-[var(--muted)]">
                        <strong className="text-[var(--ink)]">Şebeke Yük Sıçraması Önleme (24×6s iş):</strong>{" "}
                        Saatlik kapasite sınırı (Cap=8) eşzamanlı zirveyi %67 azaltırken karbon tasarrufunun %81&apos;ini (-%15.98) ve %100 deadline başarısını korur.
                      </div>
                    </>
                  )}
                </TabsContent>
              </Tabs>
            )}
          </div>
        </Drawer.Content>
      </Drawer.Portal>
    </Drawer.Root>
  );
}
