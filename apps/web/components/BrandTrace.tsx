"use client";

import { useId, useState } from "react";
import { useText } from "./Shell";
import Link from "../runtime/Link";
import trace from "../generated/brand-trace.json";
import s from "./BrandTrace.module.css";

const { original, guarded, firstCrossingMs, stepMs, windowMs, limit } = trace;
const article = "/docs/embodied-ai/mujoco-sustained-stopping";
const x = (ms: number) => 60 + (ms / windowMs) * 580;
const y = (speed: number) => 260 - speed * 4900;
const points = (values: number[]) =>
  values
    .map((v, i) => `${x(i * stepMs).toFixed(2)},${y(v).toFixed(2)}`)
    .join(" ");
const peakMs = original.indexOf(Math.max(...original)) * stepMs;
const lines = [points(original), points(guarded)];

// Draw the depth of the selected line with SVG instances, not extra series.
const mesh = Array.from({ length: 24 }, (_, index) => {
  const k = (index + 1) / 24;
  return {
    transform: `matrix(${1 - 0.09 * k} 0 0 ${1 - 0.48 * k} ${84 * k} ${125 * k})`,
    opacity: 0.59 - 0.52 * k,
  };
});

export default function BrandTrace() {
  const t = useText();
  const id = useId();
  const [ms, setMs] = useState(firstCrossingMs);
  const [active, select] = useState(0);
  const speed = (active === 0 ? original : guarded)[ms / stepMs];
  const above = speed > limit;
  const status = above
    ? t("超出阈值", "Above limit", "超過門檻")
    : t("阈值内", "Within limit", "門檻內");
  const strategies = [
    t("原策略", "Original hold", "原策略"),
    t("限幅组合", "Combined guard", "併用限制"),
  ];
  const reading = `+${ms} ms · ${speed.toFixed(5)} m/s · ${status}`;
  return (
    <section className={s.trace} aria-labelledby={id}>
      <div className={s.copy}>
        <span className={s.tag}>MUJOCO　/　SEED 2017</span>
        <h3 id={id}>
          {t("停稳后的两秒", "Two seconds after stopping", "停穩後的兩秒")}
        </h3>
        <p>
          {t(
            "位置恢复力一度压过速度阻尼。确认停稳 282 毫秒后，滑块的速度再次超过 0.04 m/s。给位置恢复力设上限，再按速度余量减弱它，滑块在这两秒内没有再次越阈。",
            "The restoring force briefly overpowered damping. At 282 ms after stop confirmation, the slider crossed 0.04 m/s again. Capping and tapering the restoring force kept it below the limit for these two seconds.",
            "位置恢復力一度壓過速度阻尼。確認停穩 282 毫秒後，滑塊的速度再次超過 0.04 m/s。為位置恢復力設定上限，再依速度餘裕減弱它，滑塊在這兩秒內未再越過門檻。",
          )}
        </p>
        <p className={s.scope}>
          {t(
            "切换策略，比较同一时刻的真实平面速度。每 2 毫秒取一个仿真样本。",
            "Switch strategies to compare actual planar speed at the same instant. Samples are 2 ms apart.",
            "切換策略，比較同一時刻的實際平面速度。每 2 毫秒取一筆模擬樣本。",
          )}
        </p>
        <div className={s.links}>
          <Link to={article}>
            {t("读实验记录", "Read the study", "讀實驗紀錄")} →
          </Link>
          <Link to={article + "#reproduce"}>
            {t("复现实验", "Reproduce the run", "重現實驗")} →
          </Link>
        </div>
      </div>
      <figure className={s.figure}>
        <div
          className={s.switch}
          role="group"
          aria-label={t("制动策略", "Braking strategy", "制動策略")}
        >
          {strategies.map((label, i) => (
            <button
              key={label}
              type="button"
              aria-pressed={active === i}
              onClick={() => select(i)}
            >
              {label}
            </button>
          ))}
        </div>
        <svg
          className={s.plot}
          viewBox="0 0 680 285"
          role="img"
          onClick={(event) => {
            const rect = event.currentTarget.getBoundingClientRect();
            const px = ((event.clientX - rect.left) * 680) / rect.width;
            const fraction = Math.min(
              1,
              Math.max(0, (px - x(0)) / (x(windowMs) - x(0))),
            );
            setMs(Math.round((fraction * windowMs) / stepMs) * stepMs);
          }}
          aria-label={t(
            "实线为选中策略，虚线为另一策略。横轴为确认停稳后的时间，纵轴为平面速度。",
            "The solid line shows the selected strategy and the dashed line shows the other. Time since stop confirmation runs horizontally and planar speed vertically.",
            "實線為選取的策略，虛線為另一策略。橫軸為確認停穩後的時間，縱軸為平面速度。",
          )}
        >
          <defs>
            <polyline id={id + "-speed"} points={lines[active]} />
          </defs>
          <g fill="none" stroke="currentColor">
            <path
              d="M60 30V260H640 M60 162H640 M60 113H640 M60 211H640 M205 30V260 M350 30V260 M495 30V260 M640 30V260"
              opacity=".22"
            />
            {mesh.map((layer, i) => (
              <use key={i} href={`#${id}-speed`} {...layer} />
            ))}
            <polyline
              points={lines[1 - active]}
              strokeDasharray="7 6"
              strokeWidth="2"
            />
            <use href={`#${id}-speed`} strokeWidth="3" />
            <path
              d={`M60 ${y(limit)}H640`}
              stroke="var(--limit)"
              strokeDasharray="12 6"
              strokeWidth="1.5"
            />
          </g>
          <g fill="var(--profile-muted)" textAnchor="end">
            <text x="50" y="268">
              0
            </text>
            <text x="50" y="169">
              .02
            </text>
            <text x="640" y="46" fill="var(--limit)">
              0.04 m/s
            </text>
          </g>
          <g fill="var(--profile-bg)" stroke="var(--limit)" strokeWidth={2.5}>
            {[firstCrossingMs, peakMs].map((time) => (
              <circle
                key={time}
                cx={x(time)}
                cy={y(original[time / stepMs])}
                r={5}
              />
            ))}
          </g>
          <g
            transform={`translate(${x(ms)} ${y(speed)})`}
            color={above ? "var(--limit)" : "var(--curve)"}
          >
            <path
              stroke="currentColor"
              strokeDasharray="3 4"
              d={`M0 0V${260 - y(speed)}`}
            />
            <circle r="16" fill="currentColor" opacity=".25" />
            <circle
              r="7"
              fill="var(--profile-ink)"
              stroke="var(--profile-bg)"
              strokeWidth="2"
            />
          </g>
        </svg>
        <div className={s.legend}>
          <span>{strategies[active]}</span>
          <span>{strategies[1 - active]}</span>
          <span>{t("速度阈值", "Limit", "速度門檻")}</span>
        </div>
        <div className={s.readout}>
          <span>+{ms} ms</span>
          <strong>
            {speed.toFixed(5)} <small>m/s</small>
          </strong>
          <span className={above ? s.above : undefined}>{status}</span>
        </div>
        <input
          type="range"
          min={0}
          max={windowMs}
          step={stepMs}
          value={ms}
          onChange={(e) => setMs(e.currentTarget.valueAsNumber)}
          aria-label={t(
            "确认停稳后的时间",
            "Time since stop confirmation",
            "確認停穩後的時間",
          )}
          aria-valuetext={strategies[active] + " · " + reading}
        />
        <div className={s.jumps}>
          <button type="button" onClick={() => setMs(0)}>
            {t("确认停稳", "Stop confirmed", "確認停穩")}
          </button>
          <button type="button" onClick={() => setMs(firstCrossingMs)}>
            {t("首次越阈", "First crossing", "首次越檻")} +{firstCrossingMs} ms
          </button>
          <button type="button" onClick={() => setMs(peakMs)}>
            {t("原策略峰值", "Original peak", "原策略峰值")} +{peakMs} ms
          </button>
          <button type="button" onClick={() => setMs(windowMs)}>
            +2.00 s
          </button>
        </div>
      </figure>
    </section>
  );
}
