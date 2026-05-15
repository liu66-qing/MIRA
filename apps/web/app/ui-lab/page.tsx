import {
  AgentProgress,
  MiraButton,
  MiraPanel,
  MiraStage,
  MirrorFrame,
  PaletteSwatches,
  PrivacyNotice,
  ResultCardPreview,
  ResultEnvelope,
  ScenarioSegment,
  StyleTagGrid,
  UploadMirrorTile,
} from "@/components/mira-ui-kit";
import { ArrowRight, Sparkles } from "lucide-react";

export default function UiLabPage() {
  return (
    <MiraStage eyebrow="Component Preview" title="MIRA 第一批界面组件">
      <div className="grid gap-5 xl:grid-cols-[1.05fr_0.95fr]">
        <div className="grid gap-5">
          <MiraPanel
            title="Mirror Entry"
            action={
              <MiraButton href="/mirror-studio" size="sm" icon={ArrowRight}>
                Try Flow
              </MiraButton>
            }
          >
            <div className="grid gap-6 lg:grid-cols-[320px_1fr] lg:items-center">
              <MirrorFrame />
              <div className="grid gap-4">
                <p className="max-w-xl text-sm leading-7 text-[#d8c7a5]">
                  首页右侧主镜框入口。它不是普通按钮，而是 MIRA 的核心动作物：轻触镜面进入 Studio。
                </p>
                <div className="grid gap-3 sm:grid-cols-2">
                  <MiraButton icon={Sparkles}>开始分析</MiraButton>
                  <MiraButton variant="ghost">保存为基准态</MiraButton>
                </div>
              </div>
            </div>
          </MiraPanel>

          <MiraPanel title="Studio Inputs">
            <div className="grid gap-5 lg:grid-cols-[0.9fr_1.1fr]">
              <UploadMirrorTile />
              <div className="grid content-start gap-5">
                <div>
                  <p className="mb-3 text-xs font-semibold uppercase tracking-[0.16em] text-[#c9a96e]">
                    场景选择
                  </p>
                  <ScenarioSegment />
                </div>
                <div>
                  <p className="mb-3 text-xs font-semibold uppercase tracking-[0.16em] text-[#c9a96e]">
                    风格偏好
                  </p>
                  <StyleTagGrid />
                </div>
              </div>
            </div>
          </MiraPanel>

          <MiraPanel title="Agent Pipeline">
            <AgentProgress />
          </MiraPanel>
        </div>

        <div className="grid gap-5">
          <MiraPanel title="Result Envelope">
            <div className="grid gap-5">
              <ResultEnvelope />
              <ResultCardPreview />
            </div>
          </MiraPanel>

          <MiraPanel title="Palette">
            <PaletteSwatches />
          </MiraPanel>

          <MiraPanel title="Trust State">
            <PrivacyNotice />
          </MiraPanel>
        </div>
      </div>
    </MiraStage>
  );
}
