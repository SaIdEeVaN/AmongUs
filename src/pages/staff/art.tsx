import React, { memo, useId, useState } from 'react';
import { CrewFull, byName } from './crew';

const W = 1920,
  H = 1080,
  VX = 960,
  VY = 470,
  SE = 0.4;
const S = [1, 0.78, 0.62, 0.52, 0.45, SE];
const topY = (s: number) => VY - VY * s;
const botY = (s: number) => VY + (H - VY) * s;
const Lw = (s: number, v: number): [number, number] => [VX * (1 - s), topY(s) + v * (botY(s) - topY(s))];
const Rw = (s: number, v: number): [number, number] => [VX * (1 + s), topY(s) + v * (botY(s) - topY(s))];
const Fl = (s: number, t: number): [number, number] => [VX + t * VX * s, botY(s)];
const Ce = (s: number, t: number): [number, number] => [VX + t * VX * s, topY(s)];
const pts = (...p: [number, number][]) => p.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' ');
const fit = (TL: [number, number], TR: [number, number], BL: [number, number], w: number, h: number) =>
  `matrix(${((TR[0] - TL[0]) / w).toFixed(4)} ${((TR[1] - TL[1]) / w).toFixed(4)} ${((BL[0] - TL[0]) / h).toFixed(4)} ${((BL[1] - TL[1]) / h).toFixed(4)} ${TL[0].toFixed(1)} ${TL[1].toFixed(1)})`;

function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function Stars({ x0, y0, x1, y1, n = 150, seed = 7 }: { x0: number; y0: number; x1: number; y1: number; n?: number; seed?: number }) {
  const r = rng(seed);
  return (
    <g>
      {Array.from({ length: n }, (_, i) => {
        const x = x0 + r() * (x1 - x0),
          y = y0 + r() * (y1 - y0),
          s = r(),
          o = 0.3 + r() * 0.7;
        return <circle key={i} cx={x} cy={y} r={0.5 + s * s * 1.9} fill={s > 0.85 ? '#cfe8ff' : '#fff'} opacity={o} />;
      })}
    </g>
  );
}

function Planet({ id, cx, cy, r }: { id: string; cx: number; cy: number; r: number }) {
  return (
    <g>
      <defs>
        <radialGradient id={`${id}pl`} cx="30%" cy="28%" r="80%">
          <stop offset="0" stopColor="#a8ecff" />
          <stop offset=".2" stopColor="#3fa9f2" />
          <stop offset=".55" stopColor="#0f4a98" />
          <stop offset="1" stopColor="#030b22" />
        </radialGradient>
        <radialGradient id={`${id}at`} cx="50%" cy="50%" r="50%">
          <stop offset=".84" stopColor="#4fc4ff" stopOpacity="0" />
          <stop offset=".965" stopColor="#8fe2ff" stopOpacity=".7" />
          <stop offset="1" stopColor="#8fe2ff" stopOpacity="0" />
        </radialGradient>
        <clipPath id={`${id}pc`}>
          <circle cx={cx} cy={cy} r={r} />
        </clipPath>
      </defs>
      <circle cx={cx} cy={cy} r={r * 1.14} fill={`url(#${id}at)`} />
      <circle cx={cx} cy={cy} r={r} fill={`url(#${id}pl)`} />
      <g clipPath={`url(#${id}pc)`} fill="none" stroke="#d8f3ff" strokeLinecap="round">
        <path d={`M${cx - r} ${cy - r * 0.25}C${cx - r * 0.45} ${cy - r * 0.55} ${cx + r * 0.15} ${cy + r * 0.05} ${cx + r} ${cy - r * 0.34}`} strokeWidth="7" opacity=".17" />
        <path d={`M${cx - r} ${cy + r * 0.12}C${cx - r * 0.4} ${cy - r * 0.2} ${cx + r * 0.3} ${cy + r * 0.4} ${cx + r} ${cy + r * 0.05}`} strokeWidth="5" opacity=".13" />
        <path d={`M${cx - r * 0.8} ${cy + r * 0.5}C${cx - r * 0.2} ${cy + r * 0.25} ${cx + r * 0.3} ${cy + r * 0.7} ${cx + r * 0.9} ${cy + r * 0.4}`} strokeWidth="6" opacity=".12" />
        <circle cx={cx + r * 0.62} cy={cy + r * 0.46} r={r * 1.1} fill="#01040c" opacity=".58" stroke="none" />
      </g>
    </g>
  );
}

function SpaceWindow({ id, tone = '#2ad8f7' }: { id: string; tone?: string }) {
  const [x0, x1, y0, y1, c] = [640, 1280, 300, 560, 46];
  const poly = pts([x0 + c, y0], [x1 - c, y0], [x1, y0 + c], [x1, y1 - c], [x1 - c, y1], [x0 + c, y1], [x0, y1 - c], [x0, y0 + c]);
  return (
    <g>
      <defs>
        <linearGradient id={`${id}sp`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#020611" />
          <stop offset=".6" stopColor="#06122b" />
          <stop offset="1" stopColor="#0a1d44" />
        </linearGradient>
        <clipPath id={`${id}wc`}>
          <polygon points={poly} />
        </clipPath>
        <filter id={`${id}wg`} x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="10" />
        </filter>
      </defs>
      <polygon points={poly} fill="none" stroke={tone} strokeWidth="14" opacity=".35" filter={`url(#${id}wg)`} />
      <polygon points={poly} fill={`url(#${id}sp)`} />
      <g clipPath={`url(#${id}wc)`}>
        <ellipse cx="780" cy="420" rx="230" ry="90" fill="#5b3bb5" opacity=".16" filter={`url(#${id}wg)`} />
        <Stars x0={x0} y0={y0} x1={x1} y1={y1} n={170} seed={11} />
        <circle cx="765" cy="392" r="21" fill="#c9d4e8" opacity=".92" />
        <circle cx="758" cy="386" r="21" fill="#02050d" opacity=".42" />
        <Planet id={id} cx={1135} cy={500} r={190} />
      </g>
      <polygon points={poly} fill="none" stroke="#0b1424" strokeWidth="26" />
      <polygon points={poly} fill="none" stroke="rgba(130,210,255,.45)" strokeWidth="2.5" />
      <polygon points={poly} fill="none" stroke="rgba(255,255,255,.07)" strokeWidth="1.5" transform="translate(0 -13)" />
    </g>
  );
}

function Neon({ id, d, color, blur = 7, opacity = 1, width }: { id: string; d: string; color: string; blur?: number; opacity?: number; width?: number }) {
  return (
    <g>
      <polygon points={d} fill={color} opacity={0.85 * opacity} filter={`url(#${id}n${blur})`} />
      <polygon points={d} fill={color} opacity={opacity} stroke={width ? color : undefined} strokeWidth={width} />
    </g>
  );
}

function HoloLeft({ color }: { color: string }) {
  const TL = Lw(0.74, 0.22),
    TR = Lw(0.56, 0.22),
    BL = Lw(0.74, 0.58),
    BR = Lw(0.56, 0.58);
  return (
    <g>
      <polygon points={pts(TL, TR, BR, BL)} fill={color} opacity=".1" />
      <polygon points={pts(TL, TR, BR, BL)} fill="none" stroke={color} strokeWidth="2.5" opacity=".9" />
      <g transform={fit(TL, TR, BL, 200, 260)} fill="none" stroke={color} strokeWidth="3" opacity=".85">
        <g transform="translate(46 30) scale(.5)">
          <path d="M100 14C137 14 160 40 160 84L160 186C160 200 154 210 144 214L144 238Q144 248 134 248L112 248Q104 248 104 240L104 222Q100 217 96 222L96 240Q96 248 88 248L66 248Q56 248 56 238L56 214C46 210 40 200 40 186L40 84C40 40 63 14 100 14Z" strokeWidth="6" />
          <rect x="74" y="46" width="94" height="50" rx="25" strokeWidth="6" />
        </g>
        {[160, 178, 196, 214].map((y, i) => (
          <rect key={y} x="22" y={y} width={[150, 110, 140, 90][i]} height="7" rx="3.5" fill={color} stroke="none" opacity=".6" />
        ))}
      </g>
    </g>
  );
}

function HoloRight({ color }: { color: string }) {
  const TL = Rw(0.56, 0.2),
    TR = Rw(0.74, 0.2),
    BL = Rw(0.56, 0.58),
    BR = Rw(0.74, 0.58);
  return (
    <g>
      <polygon points={pts(TL, TR, BR, BL)} fill={color} opacity=".1" />
      <polygon points={pts(TL, TR, BR, BL)} fill="none" stroke={color} strokeWidth="2.5" opacity=".9" />
      <g transform={fit(TL, TR, BL, 200, 260)} fill="none" stroke={color} strokeWidth="3" opacity=".85">
        <circle cx="100" cy="110" r="70" />
        <circle cx="100" cy="110" r="44" opacity=".7" />
        <circle cx="100" cy="110" r="18" opacity=".7" />
        <path d="M100 30V190M20 110H180" opacity=".6" strokeWidth="2" />
        <path d="M100 110L152 62" strokeWidth="4" />
        <circle cx="132" cy="84" r="6" fill={color} stroke="none" />
        {[208, 224, 240].map((y, i) => (
          <rect key={y} x="22" y={y} width={[150, 100, 126][i]} height="7" rx="3.5" fill={color} stroke="none" opacity=".6" />
        ))}
      </g>
    </g>
  );
}

type WallFn = (s: number, v: number) => [number, number];

function Room({
  id,
  left,
  right,
  ceil = '#9be9ff',
  ring = false,
  dim = 1,
  children,
}: {
  id: string;
  left: string;
  right: string;
  ceil?: string;
  ring?: boolean;
  dim?: number;
  children?: { window?: React.ReactNode; walls?: React.ReactNode; props?: React.ReactNode };
}) {
  const wall = (P: WallFn, side: string) =>
    S.slice(0, -1).map((s, i) => {
      const s2 = S[i + 1];
      return (
        <polygon
          key={side + i}
          points={pts(P(s, 0), P(s2, 0), P(s2, 1), P(s, 1))}
          fill={`url(#${id}${side}w)`}
          opacity={i % 2 ? 0.62 : 0.95}
          stroke="#02050b"
          strokeWidth="2"
        />
      );
    });
  const conduits = (P: WallFn) =>
    [0.2, 0.5, 0.78].map((v) => <path key={v} d={`M${P(1, v).join(' ')}L${P(SE, v).join(' ')}`} stroke="rgba(255,255,255,.07)" strokeWidth="3" fill="none" />);
  const ribs = (P: WallFn) =>
    S.map((s) => <path key={s} d={`M${P(s, 0).join(' ')}L${P(s, 1).join(' ')}`} stroke="rgba(255,255,255,.08)" strokeWidth="2" fill="none" />);

  return (
    <g>
      <defs>
        <linearGradient id={`${id}Lw`} x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#06090f" /><stop offset=".55" stopColor="#13121d" /><stop offset="1" stopColor="#1a1626" /></linearGradient>
        <linearGradient id={`${id}Rw`} x1="1" y1="0" x2="0" y2="0"><stop offset="0" stopColor="#05090f" /><stop offset=".55" stopColor="#0c1624" /><stop offset="1" stopColor="#102034" /></linearGradient>
        <linearGradient id={`${id}fl`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#0c1627" /><stop offset=".5" stopColor="#070d19" /><stop offset="1" stopColor="#03050a" /></linearGradient>
        <linearGradient id={`${id}ce`} x1="0" y1="1" x2="0" y2="0"><stop offset="0" stopColor="#0b1322" /><stop offset="1" stopColor="#03060c" /></linearGradient>
        <linearGradient id={`${id}ew`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#101b30" /><stop offset="1" stopColor="#0a1220" /></linearGradient>
        {[4, 7, 14, 28].map((b) => <filter key={b} id={`${id}n${b}`} x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation={b} /></filter>)}
        <linearGradient id={`${id}cs`} gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="282"><stop offset="0" stopColor={ceil} stopOpacity=".62" /><stop offset="1" stopColor={ceil} stopOpacity=".12" /></linearGradient>
        <radialGradient id={`${id}fs`} gradientUnits="userSpaceOnUse" cx="960" cy="800" r="760"><stop offset="0" stopColor={right} stopOpacity=".16" /><stop offset=".6" stopColor={right} stopOpacity=".04" /><stop offset="1" stopColor={right} stopOpacity="0" /></radialGradient>
        <radialGradient id={`${id}vg`} cx="50%" cy="50%" r="60%"><stop offset=".5" stopColor="#000" stopOpacity="0" /><stop offset="1" stopColor="#000" stopOpacity=".65" /></radialGradient>
      </defs>
      <rect width={W} height={H} fill="#03060d" />
      <rect x={VX * (1 - SE)} y={topY(SE)} width={2 * VX * SE} height={botY(SE) - topY(SE)} fill={`url(#${id}ew)`} />
      <path d="M576 330H640M1280 330H1344M576 600H640M1280 600H1344" stroke="rgba(255,255,255,.08)" strokeWidth="3" />
      {children?.window}
      <rect x="612" y="574" width="696" height="62" rx="6" fill="#0a1322" stroke="rgba(120,200,255,.25)" strokeWidth="1.5" />
      {Array.from({ length: 22 }, (_, i) => (
        <rect key={i} x={630 + i * 31} y={588} width="16" height="7" rx="2" fill={i % 5 === 0 ? '#ffc83d' : i % 3 === 0 ? left : right} opacity={0.5 + (i % 4) * 0.12} />
      ))}
      <rect x="622" y="610" width="676" height="3" fill={right} opacity=".25" />
      <polygon points={pts([0, H], [VX * (1 - SE), botY(SE)], [VX * (1 + SE), botY(SE)], [W, H])} fill={`url(#${id}fl)`} />
      {[-0.9, -0.55, -0.2, 0.2, 0.55, 0.9].map((t) => <path key={t} d={`M${Fl(SE, t).join(' ')}L${Fl(1, t).join(' ')}`} stroke="rgba(255,255,255,.05)" strokeWidth="2" fill="none" />)}
      {S.slice(1).map((s) => <path key={s} d={`M${Fl(s, -1).join(' ')}L${Fl(s, 1).join(' ')}`} stroke="rgba(255,255,255,.06)" strokeWidth="2" fill="none" />)}
      <polygon points={pts([0, H], [VX * (1 - SE), botY(SE)], [VX * (1 + SE), botY(SE)], [W, H])} fill={`url(#${id}fs)`} />
      <ellipse cx="960" cy="770" rx="470" ry="46" fill={right} opacity=".12" filter={`url(#${id}n28)`} />
      <ellipse cx="190" cy="960" rx="380" ry="110" fill={left} opacity=".13" filter={`url(#${id}n28)`} />
      <ellipse cx="1730" cy="960" rx="380" ry="110" fill={right} opacity=".13" filter={`url(#${id}n28)`} />
      <Neon id={id} d={pts(Fl(0.76, -0.74), Fl(0.76, -0.56), Fl(0.66, -0.56), Fl(0.66, -0.74))} color={left} />
      <Neon id={id} d={pts(Fl(0.76, 0.56), Fl(0.76, 0.74), Fl(0.66, 0.74), Fl(0.66, 0.56))} color={right} />
      <Neon id={id} d={pts(Fl(0.52, -0.5), Fl(0.52, -0.38), Fl(0.46, -0.38), Fl(0.46, -0.5))} color={left} blur={4} />
      <Neon id={id} d={pts(Fl(0.52, 0.38), Fl(0.52, 0.5), Fl(0.46, 0.5), Fl(0.46, 0.38))} color={right} blur={4} />
      <rect x="640" y="714" width="640" height="3" fill={right} opacity=".45" />
      <polygon points={pts([0, 0], [W, 0], [VX * (1 + SE), topY(SE)], [VX * (1 - SE), topY(SE)])} fill={`url(#${id}ce)`} />
      {[-0.9, -0.6, -0.3, 0, 0.3, 0.6, 0.9].map((t) => <path key={t} d={`M${Ce(SE, t).join(' ')}L${Ce(1, t).join(' ')}`} stroke="rgba(255,255,255,.05)" strokeWidth="2" fill="none" />)}
      {S.slice(1).map((s) => <path key={s} d={`M${Ce(s, -1).join(' ')}L${Ce(s, 1).join(' ')}`} stroke="rgba(255,255,255,.06)" strokeWidth="2" fill="none" />)}
      <polygon points={pts(Ce(1, -0.09), Ce(1, 0.09), Ce(SE, 0.09), Ce(SE, -0.09))} fill={`url(#${id}cs)`} filter={`url(#${id}n14)`} />
      <polygon points={pts(Ce(1, -0.045), Ce(1, 0.045), Ce(SE, 0.045), Ce(SE, -0.045))} fill={`url(#${id}cs)`} />
      <Neon id={id} d={pts(Ce(1, -0.66), Ce(1, -0.58), Ce(SE, -0.58), Ce(SE, -0.66))} color={left} blur={7} />
      <Neon id={id} d={pts(Ce(1, 0.58), Ce(1, 0.66), Ce(SE, 0.66), Ce(SE, 0.58))} color={right} blur={7} />
      {ring && (
        <g>
          <ellipse cx="960" cy="86" rx="330" ry="64" fill="none" stroke={right} strokeWidth="18" opacity=".55" filter={`url(#${id}n14)`} />
          <ellipse cx="960" cy="86" rx="330" ry="64" fill="none" stroke="#bdf3ff" strokeWidth="6" opacity=".85" />
          <ellipse cx="960" cy="86" rx="250" ry="46" fill="none" stroke={right} strokeWidth="3" opacity=".6" />
        </g>
      )}
      {wall(Lw, 'L')}
      {wall(Rw, 'R')}
      {ribs(Lw)}
      {ribs(Rw)}
      {conduits(Lw)}
      {conduits(Rw)}
      {[1, 3].map((i) =>
        ([[Lw, left], [Rw, right]] as const).map(([P, c], k) => (
          <polygon key={`${i}${k}`} points={pts(P(S[i], 0.3), P(S[i + 1], 0.3), P(S[i + 1], 0.72), P(S[i], 0.72))} fill="#000" opacity=".3" stroke={c} strokeOpacity=".16" strokeWidth="2" />
        )),
      )}
      {[0, 2, 4].map((i) =>
        ([[Lw, left], [Rw, right]] as const).map(([P, c], k) => {
          const m = (S[i] + S[i + 1]) / 2,
            d = 0.006 + (m - SE) * 0.012;
          return <Neon key={`${i}${k}`} id={id} d={pts(P(m - d, 0.3), P(m + d, 0.3), P(m + d, 0.7), P(m - d, 0.7))} color={c} blur={4} opacity={0.75} />;
        }),
      )}
      <polygon points={pts(Lw(1, 0), Lw(SE, 0), Lw(SE, 1), Lw(1, 1))} fill={left} opacity=".06" />
      <polygon points={pts(Rw(1, 0), Rw(SE, 0), Rw(SE, 1), Rw(1, 1))} fill={right} opacity=".07" />
      <polygon points={pts(Lw(1, 0.8), Lw(SE, 0.8), Lw(SE, 1), Lw(1, 1))} fill="#000" opacity=".28" />
      <polygon points={pts(Rw(1, 0.8), Rw(SE, 0.8), Rw(SE, 1), Rw(1, 1))} fill="#000" opacity=".28" />
      <Neon id={id} d={pts(Lw(1, 0.07), Lw(SE, 0.07), Lw(SE, 0.1), Lw(1, 0.1))} color={left} />
      <Neon id={id} d={pts(Rw(1, 0.07), Rw(SE, 0.07), Rw(SE, 0.1), Rw(1, 0.1))} color={right} />
      <Neon id={id} d={pts(Lw(1, 0.9), Lw(SE, 0.9), Lw(SE, 0.925), Lw(1, 0.925))} color={left} blur={4} opacity={0.8} />
      <Neon id={id} d={pts(Rw(1, 0.9), Rw(SE, 0.9), Rw(SE, 0.925), Rw(1, 0.925))} color={right} blur={4} opacity={0.8} />
      <Neon id={id} d={pts(Lw(SE, 0.02), [VX * (1 - SE) + 14, topY(SE)], [VX * (1 - SE) + 14, botY(SE)], Lw(SE, 0.98))} color={left} blur={7} opacity={0.9} />
      <Neon id={id} d={pts(Rw(SE, 0.02), [VX * (1 + SE) - 14, topY(SE)], [VX * (1 + SE) - 14, botY(SE)], Rw(SE, 0.98))} color={right} blur={7} opacity={0.9} />
      {children?.walls}
      {children?.props}
      <rect width={W} height={H} fill={`url(#${id}vg)`} opacity={dim} />
    </g>
  );
}

function Crate({ x, y, w, h, color, flip = false }: { x: number; y: number; w: number; h: number; color: string; flip?: boolean }) {
  const m = flip ? -1 : 1;
  const X = (dx: number) => x + m * dx;
  return (
    <g>
      <polygon points={pts([X(0), y], [X(w), y - 34], [X(w), y + h - 34], [X(0), y + h])} fill="#0a0f1a" stroke="#02050b" strokeWidth="3" />
      <polygon points={pts([X(0), y], [X(w), y - 34], [X(w * 0.86), y - 54], [X(-w * 0.1), y - 18])} fill="#151f33" stroke="#02050b" strokeWidth="3" />
      <path d={`M${X(0)} ${y}L${X(w)} ${y - 34}`} stroke={color} strokeWidth="3" opacity=".85" />
      <polygon points={pts([X(w * 0.14), y + h * 0.5], [X(w * 0.9), y + h * 0.5 - 30], [X(w * 0.9), y + h * 0.5 - 6], [X(w * 0.14), y + h * 0.5 + 20])} fill="#f5c518" opacity=".85" />
      <polygon points={pts([X(w * 0.14), y + h * 0.5], [X(w * 0.9), y + h * 0.5 - 30], [X(w * 0.9), y + h * 0.5 - 6], [X(w * 0.14), y + h * 0.5 + 20])} fill="url(#hazard-stripes)" opacity=".5" />
    </g>
  );
}

const HAZARD = (
  <defs>
    <pattern id="hazard-stripes" width="26" height="26" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)">
      <rect width="13" height="26" fill="#12131a" />
    </pattern>
  </defs>
);

function Distant() {
  return (
    <g opacity=".92">
      <g transform="translate(700 540)"><CrewFull color={byName('yellow')} size={120} rim="#ffb13c" legs /></g>
      <g transform="translate(1130 545)"><CrewFull color={byName('purple')} size={116} flip rim="#b794ff" /></g>
    </g>
  );
}

const VARIANTS: Record<string, { left: string; right: string; ceil?: string; ring?: boolean }> = {
  bridge: { left: '#ff3b3b', right: '#2ad8f7' },
  bay: { left: '#ff3b3b', right: '#2ad8f7' },
  lobby: { left: '#ff3b3b', right: '#2ad8f7', ring: true },
  deck: { left: '#2ad8f7', right: '#2ad8f7' },
  meeting: { left: '#ff3b3b', right: '#ff5a3c', ceil: '#ff8a8a' },
  crew: { left: '#2ad8f7', right: '#2ad8f7' },
  impostor: { left: '#ff3b3b', right: '#ff3b3b' },
};

const VectorScene = memo(function VectorScene({ variant = 'bridge', crew = false, blur = false, dim = false }: { variant?: string; crew?: boolean; blur?: boolean; dim?: boolean }) {
  const id = useId().replace(/:/g, '');
  const v = VARIANTS[variant] || VARIANTS.bridge;
  const windowNode = <SpaceWindow id={id} tone={v.right} />;
  const walls = (
    <g>
      {variant !== 'meeting' && <HoloLeft color={v.left} />}
      {variant !== 'meeting' && <HoloRight color={v.right} />}
      {variant === 'meeting' && <MeetingSign />}
    </g>
  );
  const props = (
    <g>
      {HAZARD}
      {(variant === 'bridge' || variant === 'bay' || variant === 'lobby') && <Distant />}
      {(variant === 'bridge' || variant === 'bay' || variant === 'lobby') && (
        <>
          <Crate x={0} y={840} w={250} h={240} color={v.left} />
          <Crate x={1920} y={840} w={250} h={240} color={v.right} flip />
        </>
      )}
      {variant === 'meeting' && <MeetingTable id={id} />}
      {crew && variant === 'bridge' && (
        <>
          <g transform="translate(150 585)"><CrewFull color={byName('red')} size={500} rim="#ff5a5a" /></g>
          <g transform="translate(1370 585)"><CrewFull color={byName('cyan')} size={500} flip rim="#2ad8f7" /></g>
        </>
      )}
      {crew && variant === 'bay' && (
        <>
          <g transform="translate(150 560)"><CrewFull color={byName('red')} size={470} rim="#ff5a5a" /></g>
          <Crate x={110} y={900} w={330} h={200} color={v.left} />
          <g transform="translate(1350 570)"><CrewFull color={byName('cyan')} size={460} flip rim="#2ad8f7" /></g>
          <Crate x={1810} y={900} w={330} h={200} color={v.right} flip />
        </>
      )}
    </g>
  );
  return (
    <div className={`scene ${blur ? 'scene-blur' : dim ? 'scene-dim' : ''}`} aria-hidden="true">
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid slice">
        <Room id={id} left={v.left} right={v.right} ceil={v.ceil} ring={v.ring} dim={variant === 'meeting' ? 1.1 : 0.9}>
          {{ window: windowNode, walls, props }}
        </Room>
        {variant === 'meeting' && <rect width={W} height={H} fill="#d4202c" opacity=".13" />}
      </svg>
      <div className="scene-veil" />
    </div>
  );
});

function MeetingSign() {
  const TL = Lw(0.74, 0.2),
    TR = Lw(0.5, 0.2),
    BL = Lw(0.74, 0.62);
  return (
    <g>
      <polygon points={pts(TL, TR, Lw(0.5, 0.62), BL)} fill="#3a0a10" stroke="#ff3b3b" strokeWidth="3" opacity=".95" />
      <g transform={fit(TL, TR, BL, 300, 240)}>
        <path d="M150 28L188 92H112Z" fill="none" stroke="#ff4a4a" strokeWidth="8" strokeLinejoin="round" opacity=".9" />
        <path d="M150 52V74" stroke="#ff4a4a" strokeWidth="7" strokeLinecap="round" />
        <circle cx="150" cy="84" r="3.6" fill="#ff4a4a" />
        <text x="150" y="150" textAnchor="middle" fontFamily="Bangers, Fredoka Variable, sans-serif" fontSize="58" fill="#ff7a7a" letterSpacing="2">EMERGENCY</text>
        <text x="150" y="208" textAnchor="middle" fontFamily="Bangers, Fredoka Variable, sans-serif" fontSize="58" fill="#ff7a7a" letterSpacing="2">MEETING</text>
      </g>
    </g>
  );
}

function MeetingTable({ id }: { id: string }) {
  const spots: [number, number, string][] = [
    [-300, 650, 'purple'],
    [-150, 620, 'yellow'],
    [150, 620, 'cyan'],
    [300, 650, 'green'],
  ];
  return (
    <g>
      <ellipse cx="960" cy="905" rx="520" ry="96" fill="#ff3b3b" opacity=".16" filter={`url(#${id}n28)`} />
      <ellipse cx="960" cy="900" rx="430" ry="78" fill="#0b0a12" stroke="#ff4a4a" strokeWidth="5" />
      <ellipse cx="960" cy="900" rx="430" ry="78" fill="none" stroke="#ff4a4a" strokeWidth="14" opacity=".35" filter={`url(#${id}n7)`} />
      <ellipse cx="960" cy="896" rx="300" ry="52" fill="none" stroke="#ff7a7a" strokeWidth="2.5" opacity=".6" />
      <path d="M850 896h220M960 856v80" stroke="#ff7a7a" strokeWidth="2" opacity=".45" />
      {spots.map(([dx, y, color], i) => (
        <g key={i} transform={`translate(${960 + dx - 50} ${y})`}>
          <CrewFull color={byName(color)} size={150} flip={dx > 0} rim="#ff5a5a" />
        </g>
      ))}
    </g>
  );
}

const VectorRoleScene = memo(function VectorRoleScene({ tone = 'crew' }: { tone?: string }) {
  const id = useId().replace(/:/g, '');
  const color = ({ impostor: '#ff3b3b', detective: '#b79cff' } as Record<string, string>)[tone] || '#2ad8f7';
  const suit = ({ impostor: byName('red'), detective: byName('purple') } as Record<string, ReturnType<typeof byName>>)[tone] || byName('cyan');
  const bg = ({ impostor: '#3a0710', detective: '#24104d' } as Record<string, string>)[tone] || '#06324a';
  return (
    <div className="scene" aria-hidden="true">
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid slice">
        <defs>
          <radialGradient id={`${id}fog`} cx="50%" cy="100%" r="70%"><stop offset="0" stopColor={color} stopOpacity=".34" /><stop offset="1" stopColor={color} stopOpacity="0" /></radialGradient>
          <radialGradient id={`${id}bg`} cx="40%" cy="38%" r="80%"><stop offset="0" stopColor={bg} /><stop offset="1" stopColor="#02050b" /></radialGradient>
          <linearGradient id={`${id}fl`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#050a14" /><stop offset="1" stopColor="#02040a" /></linearGradient>
          <filter id={`${id}b`} x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="14" /></filter>
        </defs>
        <rect width={W} height={H} fill={`url(#${id}bg)`} />
        <Stars x0={0} y0={0} x1={W} y1={640} n={230} seed={5} />
        <g opacity=".95"><Planet id={id} cx={1640} cy={330} r={200} /></g>
        <rect y="640" width={W} height="440" fill={`url(#${id}fl)`} />
        <path d="M0 640H1920" stroke={color} strokeWidth="2" opacity=".35" />
        {[0, 1, 2, 3, 4].map((i) => <path key={i} d={`M${960 + (i - 2) * 380} 640L${960 + (i - 2) * 900} 1080`} stroke={color} strokeWidth="1.5" opacity=".13" />)}
        {[700, 770, 860, 980].map((y, i) => <path key={y} d={`M0 ${y}H1920`} stroke={color} strokeWidth="1.5" opacity={0.15 - i * 0.025} />)}
        <ellipse cx="760" cy="835" rx="380" ry="62" fill="none" stroke={color} strokeWidth="26" opacity=".35" filter={`url(#${id}b)`} />
        <ellipse cx="760" cy="835" rx="380" ry="62" fill="#02060d" stroke={color} strokeWidth="5" />
        <ellipse cx="760" cy="835" rx="290" ry="44" fill="none" stroke={color} strokeWidth="2" opacity=".6" />
        <g transform="translate(560 940) scale(1 -.5)" opacity=".16"><CrewFull color={suit} size={640} holo rim={color} /></g>
        <rect y="560" width={W} height="520" fill={`url(#${id}fog)`} />
        <g transform="translate(470 150)"><CrewFull color={suit} size={700} holo rim={color} /></g>
        {tone === 'impostor' && <rect width={W} height={H} fill="#ff1f1f" opacity=".05" className="glitch" />}
      </svg>
      <div className="scene-veil" />
    </div>
  );
});

const VectorSpaceScene = memo(function VectorSpaceScene({ crewColor = 'red', ejected = true }: { crewColor?: string; ejected?: boolean }) {
  const id = useId().replace(/:/g, '');
  const c = byName(crewColor);
  return (
    <div className="scene" aria-hidden="true">
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid slice">
        <defs>
          <radialGradient id={`${id}bg`} cx="60%" cy="45%" r="80%"><stop offset="0" stopColor="#0a1a40" /><stop offset="1" stopColor="#01030a" /></radialGradient>
          <filter id={`${id}b`} x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="30" /></filter>
        </defs>
        <rect width={W} height={H} fill={`url(#${id}bg)`} />
        <Stars x0={0} y0={0} x1={W} y1={H} n={260} seed={21} />
        <ellipse cx="1400" cy="400" rx="520" ry="260" fill="#3b2a8f" opacity=".2" filter={`url(#${id}b)`} />
        <Planet id={id} cx={1480} cy={760} r={380} />
        {ejected && <g className="drift" style={{ transformOrigin: '1560px 300px' }}><g transform="translate(1460 140) rotate(24 100 130)"><CrewFull color={c} size={300} /></g></g>}
        <path d="M0 0H1920V1080H0Z" fill="none" stroke="#050912" strokeWidth="90" />
        <path d="M60 60H1860V1020H60Z" fill="none" stroke="rgba(255,90,90,.35)" strokeWidth="3" />
        <path d="M260 60L120 330M1700 60L1840 330" stroke="#02050b" strokeWidth="40" opacity=".7" />
      </svg>
      <div className="scene-veil" />
    </div>
  );
});

const VectorPodiumScene = memo(function VectorPodiumScene() {
  const id = useId().replace(/:/g, '');
  return (
    <div className="scene" aria-hidden="true">
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid slice">
        <defs>
          <linearGradient id={`${id}cone`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#ffd76a" stopOpacity=".5" /><stop offset="1" stopColor="#ffd76a" stopOpacity="0" /></linearGradient>
          <radialGradient id={`${id}bg`} cx="50%" cy="30%" r="80%"><stop offset="0" stopColor="#2a1c08" /><stop offset=".6" stopColor="#0b0b18" /><stop offset="1" stopColor="#03050b" /></radialGradient>
          <linearGradient id={`${id}fl`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#1a1408" /><stop offset="1" stopColor="#03050a" /></linearGradient>
        </defs>
        <rect width={W} height={H} fill={`url(#${id}bg)`} />
        <polygon points="700,0 1220,0 1500,1080 420,1080" fill={`url(#${id}cone)`} opacity=".55" />
        <polygon points="120,0 360,0 700,1080 -200,1080" fill={`url(#${id}cone)`} opacity=".25" />
        <polygon points="1560,0 1800,0 2120,1080 1220,1080" fill={`url(#${id}cone)`} opacity=".25" />
        <polygon points="0,760 1920,760 1920,1080 0,1080" fill={`url(#${id}fl)`} />
        <path d="M0 760H1920" stroke="#ffd76a" strokeWidth="2" opacity=".35" />
        <path d="M0 0H1920V1080H0Z" fill="none" stroke="#050912" strokeWidth="70" />
        <g opacity=".85">
          <g transform="translate(40 600)"><CrewFull color={byName('green')} size={420} rim="#6ff0a0" /></g>
          <g transform="translate(1480 590)"><CrewFull color={byName('purple')} size={430} flip rim="#b794ff" /></g>
        </g>
      </svg>
      <div className="scene-veil" />
    </div>
  );
});

const ART = `${(import.meta.env && import.meta.env.BASE_URL) || '/'}art/`;

function Photo({
  name,
  position = 'center',
  mobile,
  blur = false,
  dim = false,
  fallback,
}: {
  name: string;
  position?: string;
  mobile?: string;
  blur?: boolean;
  dim?: boolean;
  fallback: React.ReactNode;
}) {
  const [state, setState] = useState<'loading' | 'ready' | 'failed'>('loading');
  if (state === 'failed') return <>{fallback}</>;
  const style = {
    '--pos': position,
    '--pos-m': mobile || position,
    opacity: state === 'ready' ? 1 : 0,
  } as React.CSSProperties;
  return (
    <div className={`scene ${blur ? 'scene-blur' : dim ? 'scene-dim' : ''}`} aria-hidden="true">
      <img
        src={`${ART}${name}.webp`}
        alt=""
        decoding="async"
        fetchPriority="high"
        onLoad={() => setState('ready')}
        onError={() => setState('failed')}
        style={style}
      />
      <div className="scene-veil" />
    </div>
  );
}

const PICTURE: Record<string, [string, string, string]> = {
  bridge: ['hero', 'center', '20% center'],
  bay: ['bay', 'center', '50% center'],
  lobby: ['lobby', 'center', '50% center'],
  deck: ['deck', '60% center', '60% center'],
  meeting: ['meeting', 'center', '50% center'],
};

export const Scene = memo(function Scene({
  variant = 'bridge',
  crew = false,
  blur = false,
  dim = false,
}: {
  variant?: string;
  crew?: boolean;
  blur?: boolean;
  dim?: boolean;
}) {
  const [name, position, mobile] = PICTURE[variant] || PICTURE.bridge;
  return <Photo name={name} position={position} mobile={mobile} blur={blur} dim={dim} fallback={<VectorScene variant={variant} crew={crew} blur={blur} dim={dim} />} />;
});

export const RoleScene = memo(function RoleScene({ tone = 'crew' }: { tone?: string }) {
  const name = ({ impostor: 'role-impostor', detective: 'role-detective' } as Record<string, string>)[tone] || 'role-crew';
  return <Photo name={name} position="38% center" mobile="30% center" fallback={<VectorRoleScene tone={tone} />} />;
});

export const SpaceScene = memo(function SpaceScene({ crewColor = 'red', ejected = true }: { crewColor?: string; ejected?: boolean }) {
  return (
    <Photo
      name={ejected ? 'eject' : 'no-eject'}
      position={ejected ? '70% center' : 'center'}
      mobile={ejected ? '82% center' : 'center'}
      fallback={<VectorSpaceScene crewColor={crewColor} ejected={ejected} />}
    />
  );
});

export const PodiumScene = memo(function PodiumScene() {
  return <Photo name="podium" fallback={<VectorPodiumScene />} />;
});

export function Laurel({ size = 84 }: { size?: number }) {
  const leaf = (i: number, flip: boolean) => {
    const t = i / 8,
      a = flip ? -1 : 1;
    const x = 50 + a * (28 - 6 * Math.sin(t * Math.PI) - t * 10),
      y = 84 - t * 62;
    return <ellipse key={`${flip ? 'r' : 'l'}${i}`} cx={x} cy={y} rx="3.6" ry="8" fill="url(#lg)" transform={`rotate(${a * (28 + t * 40)} ${x} ${y})`} />;
  };
  return (
    <svg width={size} height={size} viewBox="0 0 100 100" role="img" aria-label="Trophy" style={{ filter: 'drop-shadow(0 0 10px rgba(255,200,61,.55))' }}>
      <defs>
        <linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#ffe9a0" /><stop offset="1" stopColor="#d99a1c" /></linearGradient>
      </defs>
      {Array.from({ length: 9 }, (_, i) => leaf(i, false))}
      {Array.from({ length: 9 }, (_, i) => leaf(i, true))}
      <path d="M38 24h24v18a12 12 0 0 1-24 0V24Z" fill="url(#lg)" />
      <path d="M38 28h-8c0 9 4 13 9 14M62 28h8c0 9-4 13-9 14" fill="none" stroke="#e8b23a" strokeWidth="3" strokeLinecap="round" />
      <path d="M50 54v10M40 68h20" stroke="#e8b23a" strokeWidth="4" strokeLinecap="round" />
      <rect x="36" y="66" width="28" height="7" rx="2" fill="#c98a14" />
    </svg>
  );
}

export function Confetti({ n = 46 }: { n?: number }) {
  const r = rng(99);
  const colors = ['#ffd75e', '#ff5a5a', '#2ad8f7', '#3ee08a', '#b79cff', '#ff9be0'];
  return (
    <div aria-hidden="true">
      {Array.from({ length: n }, (_, i) => (
        <i key={i} className="confetti" style={{ left: `${r() * 100}%`, background: colors[i % colors.length], animationDuration: `${5 + r() * 6}s`, animationDelay: `${-r() * 10}s`, opacity: 0.85 }} />
      ))}
    </div>
  );
}
